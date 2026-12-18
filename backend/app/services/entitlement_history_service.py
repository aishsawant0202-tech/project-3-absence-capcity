"""Business logic for entitlement corrections, updates, carry-over and audit history
(Member 2, US-E06, US-E04 and US-E05).

record_change() is also used by US-E04 (update) and US-E05 (carry-over),
so every change to an entitlement ends up in the same history.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import CurrentUser
from app.errors import ApiError, NOT_FOUND, VALIDATION_ERROR
from app.models import AbsenceEntitlement, EntitlementHistory, SystemRole
from app.models.entitlement_history import (
    CHANGE_CARRY_OVER,
    CHANGE_CORRECTION,
    CHANGE_EXPIRY,
    CHANGE_UPDATE,
)
from app.schemas.entitlement_history import (
    CarryOverCreate,
    EntitlementAdjustmentCreate,
    EntitlementUpdate,
    YearEndItem,
    YearEndReport,
)

FORBIDDEN = "FORBIDDEN"
NO_TARGET_ENTITLEMENT = "NO_TARGET_ENTITLEMENT"
CARRY_OVER_EXISTS = "CARRY_OVER_EXISTS"
TOO_EARLY = "TOO_EARLY"

# Company rule: at most 5 days can move into the next year.
MAX_CARRY_OVER_DAYS = Decimal(5)


def get_entitlement(db: Session, entitlement_id: int) -> AbsenceEntitlement:
    """Return one entitlement, or 404 if it does not exist."""
    entitlement = db.get(AbsenceEntitlement, entitlement_id)
    if entitlement is None:
        raise ApiError(404, NOT_FOUND, "Entitlement not found.")
    return entitlement


def record_change(
    db: Session,
    entitlement: AbsenceEntitlement,
    change_type: str,
    old_value: Decimal,
    new_value: Decimal,
    reason: str,
    changed_by_employee_id: int,
) -> EntitlementHistory:
    """Add one history row. Does not commit: the caller commits with the change."""
    entry = EntitlementHistory(
        entitlement_id=entitlement.id,
        change_type=change_type,
        amount=new_value - old_value,
        old_value=old_value,
        new_value=new_value,
        reason=reason,
        changed_by_employee_id=changed_by_employee_id,
    )
    db.add(entry)
    return entry


def create_adjustment(
    db: Session,
    user: CurrentUser,
    entitlement_id: int,
    data: EntitlementAdjustmentCreate,
) -> EntitlementHistory:
    """Correct the allocated amount by +/- days and record why."""
    entitlement = get_entitlement(db, entitlement_id)

    old_value = entitlement.allocated_amount
    new_value = old_value + data.amount

    # The allocation can never be negative.
    if new_value < 0:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            f"The allocated amount cannot become negative ({new_value}).",
        )

    # Days already taken cannot be removed.
    if new_value + entitlement.carried_over_amount < entitlement.used_amount:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            f"The balance cannot drop below the {entitlement.used_amount} days already used.",
        )

    entitlement.allocated_amount = new_value
    entry = record_change(
        db,
        entitlement,
        CHANGE_CORRECTION,
        old_value,
        new_value,
        data.reason,
        user.employee_id,
    )
    db.commit()
    db.refresh(entry)
    return entry


def list_history(
    db: Session, user: CurrentUser, entitlement_id: int
) -> list[EntitlementHistory]:
    """Newest first. HR Admin sees any entitlement, an employee only their own."""
    entitlement = get_entitlement(db, entitlement_id)

    if user.role != SystemRole.HR_ADMIN and user.employee_id != entitlement.employee_id:
        raise ApiError(403, FORBIDDEN, "You can only view the history of your own entitlements.")

    query = (
        select(EntitlementHistory)
        .where(EntitlementHistory.entitlement_id == entitlement_id)
        .order_by(EntitlementHistory.created_at.desc(), EntitlementHistory.id.desc())
    )
    return list(db.scalars(query).all())


# ===================== US-E04: update =====================

DEFAULT_UPDATE_REASON = "Annual entitlement update"


def update_entitlement(
    db: Session,
    user: CurrentUser,
    entitlement_id: int,
    data: EntitlementUpdate,
) -> AbsenceEntitlement:
    """Set a new total allocation (for example after a contract change) and record it."""
    entitlement = get_entitlement(db, entitlement_id)

    old_value = entitlement.allocated_amount
    new_value = data.allocated_amount

    if new_value == old_value:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            f"The allocated amount is already {old_value}. Nothing to change.",
        )

    # Days already taken cannot be removed.
    if new_value + entitlement.carried_over_amount < entitlement.used_amount:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            f"The balance cannot drop below the {entitlement.used_amount} days already used.",
        )

    entitlement.allocated_amount = new_value
    record_change(
        db,
        entitlement,
        CHANGE_UPDATE,
        old_value,
        new_value,
        data.reason or DEFAULT_UPDATE_REASON,
        user.employee_id,
    )
    db.commit()
    db.refresh(entitlement)
    return entitlement


def _reduce_balance(e: AbsenceEntitlement, days: Decimal) -> None:
    """Remove days from an entitlement: first from the allocation, the rest from its carried-over days."""
    from_allocated = min(days, e.allocated_amount)
    e.allocated_amount -= from_allocated
    e.carried_over_amount -= days - from_allocated


def _move_days(
    db: Session,
    user: CurrentUser,
    source: AbsenceEntitlement,
    target: AbsenceEntitlement,
    amount: Decimal,
    remaining: Decimal,
    reason: str | None,
) -> None:
    """Move `amount` days from source (old year) to target (next year). Does not commit."""
    next_period = target.leave_period
    # Take the days out of the old period, so they cannot be used twice:
    # first from the allocation, the rest (if any) from its own carried-over days.
    # In the history of the old period, old_value/new_value are remaining days.
    _reduce_balance(source, amount)
    record_change(
        db,
        source,
        CHANGE_CARRY_OVER,
        remaining,
        remaining - amount,
        f"Carried over to {next_period}",
        user.employee_id,
    )

    # Add the days to the new period.
    old_value = target.carried_over_amount
    target.carried_over_amount = old_value + amount
    record_change(
        db,
        target,
        CHANGE_CARRY_OVER,
        old_value,
        target.carried_over_amount,
        reason or f"Carry-over from {source.leave_period}",
        user.employee_id,
    )


# ===================== US-E05: carry-over =====================

def carry_over(
    db: Session,
    user: CurrentUser,
    entitlement_id: int,
    data: CarryOverCreate,
) -> AbsenceEntitlement:
    """Move unused days from one leave period into the next one.

    Example: 5 days left in 2026 -> carried_over_amount of 2027 becomes 5.
    Returns the entitlement of the next period.
    """
    source = get_entitlement(db, entitlement_id)

    # 1. How many days are left in the old period?
    remaining = source.allocated_amount + source.carried_over_amount - source.used_amount
    if remaining <= 0:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "There are no remaining days to carry over.",
        )

    # 2. Default: carry over what is left, but at most 5 days.
    amount = data.amount if data.amount is not None else min(remaining, MAX_CARRY_OVER_DAYS)
    if amount > MAX_CARRY_OVER_DAYS:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            f"At most {MAX_CARRY_OVER_DAYS} days can be carried over.",
        )
    if amount > remaining:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            f"Only {remaining} days are left. You cannot carry over {amount}.",
        )

    # 3. The entitlement for the next period must already exist (created with US-E02).
    next_period = source.leave_period + 1
    target = db.scalar(
        select(AbsenceEntitlement).where(
            AbsenceEntitlement.employee_id == source.employee_id,
            AbsenceEntitlement.absence_type_id == source.absence_type_id,
            AbsenceEntitlement.leave_period == next_period,
        )
    )
    if target is None:
        raise ApiError(
            400,
            NO_TARGET_ENTITLEMENT,
            f"Create the entitlement for {next_period} first, then carry over.",
        )

    # 4. Carry-over is done only once per period.
    if target.carried_over_amount > 0:
        raise ApiError(
            409,
            CARRY_OVER_EXISTS,
            f"Days were already carried over into {next_period}.",
        )

    # 5. Move the days and write both history rows.
    _move_days(db, user, source, target, amount, remaining, data.reason)
    db.commit()
    db.refresh(target)
    return target



# ===================== US-E05: year-end job for everybody (German law, BUrlG section 7) =====================
#
# Law: leave must be taken in the calendar year. Unused days move automatically into the
# next year and must be taken by 31 March; after that the unused carried-over days expire.
# Here HR Admin starts both steps with one call each, for all employees at once.

CARRY_OVER_DEADLINE_MONTH = 3
CARRY_OVER_DEADLINE_DAY = 31


def _next_year_entitlement(db: Session, source: AbsenceEntitlement) -> AbsenceEntitlement | None:
    return db.scalar(
        select(AbsenceEntitlement).where(
            AbsenceEntitlement.employee_id == source.employee_id,
            AbsenceEntitlement.absence_type_id == source.absence_type_id,
            AbsenceEntitlement.leave_period == source.leave_period + 1,
        )
    )


def _item(e: AbsenceEntitlement, days: Decimal, status: str, reason: str) -> YearEndItem:
    return YearEndItem(
        entitlement_id=e.id,
        employee_id=e.employee_id,
        absence_type_id=e.absence_type_id,
        days=float(days),
        status=status,
        reason=reason,
    )


def _report(year: int, items: list[YearEndItem]) -> YearEndReport:
    skipped = sum(1 for i in items if i.status == "SKIPPED")
    return YearEndReport(year=year, done=len(items) - skipped, skipped=skipped, items=items)


def run_year_end_carry_over(db: Session, user: CurrentUser, year: int) -> YearEndReport:
    """Move the remaining days of `year` into `year + 1`, for every employee (at most 5 days each)."""
    entitlements = db.scalars(
        select(AbsenceEntitlement)
        .where(AbsenceEntitlement.leave_period == year)
        .order_by(AbsenceEntitlement.id)
    ).all()

    items: list[YearEndItem] = []
    for source in entitlements:
        remaining = source.allocated_amount + source.carried_over_amount - source.used_amount
        if remaining <= 0:
            items.append(_item(source, Decimal(0), "SKIPPED", "No remaining days."))
            continue

        target = _next_year_entitlement(db, source)
        if target is None:
            # Fully automatic: the new year gets the same allocation as the old year.
            target = AbsenceEntitlement(
                employee_id=source.employee_id,
                absence_type_id=source.absence_type_id,
                leave_period=year + 1,
                allocated_amount=source.allocated_amount,
                carried_over_amount=Decimal(0),
                used_amount=Decimal(0),
            )
            db.add(target)
            db.flush()  # gives target.id
        if target.carried_over_amount > 0:
            items.append(_item(source, remaining, "SKIPPED", f"Days were already carried over into {year + 1}."))
            continue

        amount = min(remaining, MAX_CARRY_OVER_DAYS)
        _move_days(db, user, source, target, amount, remaining, f"Year-end carry-over from {year}")
        reason = f"Carried over to {year + 1}, usable until 31.03.{year + 1}."

        # Days above the limit are not carried over: they expire with the old year.
        rest = remaining - amount
        if rest > 0:
            _reduce_balance(source, rest)
            record_change(
                db,
                source,
                CHANGE_EXPIRY,
                rest,
                Decimal(0),
                f"Only {MAX_CARRY_OVER_DAYS} days can be carried over. {rest} days expired on 31.12.{year}",
                user.employee_id,
            )
            reason += f" {rest} days above the limit of {MAX_CARRY_OVER_DAYS} expired."
        items.append(_item(source, amount, "CARRIED", reason))

    db.commit()
    return _report(year, items)


def run_carry_over_expiry(
    db: Session, user: CurrentUser, year: int, today: date | None = None
) -> YearEndReport:
    """After 31 March of `year`, remove carried-over days of `year` that were not used.

    Days taken in `year` use the carried-over days first, so only
    carried_over - used (if above 0) expires.
    """
    today = today or date.today()
    deadline = date(year, CARRY_OVER_DEADLINE_MONTH, CARRY_OVER_DEADLINE_DAY)
    if today <= deadline:
        raise ApiError(
            400,
            TOO_EARLY,
            f"Carried-over days of {year} can be used until {deadline:%d.%m.%Y}. Run this after that date.",
        )

    entitlements = db.scalars(
        select(AbsenceEntitlement)
        .where(
            AbsenceEntitlement.leave_period == year,
            AbsenceEntitlement.carried_over_amount > 0,
        )
        .order_by(AbsenceEntitlement.id)
    ).all()

    already_expired = set(
        db.scalars(
            select(EntitlementHistory.entitlement_id).where(EntitlementHistory.change_type == CHANGE_EXPIRY)
        ).all()
    )

    items: list[YearEndItem] = []
    for e in entitlements:
        if e.id in already_expired:
            continue  # done before, never twice
        unused = e.carried_over_amount - e.used_amount
        if unused <= 0:
            items.append(_item(e, Decimal(0), "SKIPPED", "All carried-over days were used."))
            continue

        old_value = e.carried_over_amount
        e.carried_over_amount = old_value - unused
        record_change(
            db,
            e,
            CHANGE_EXPIRY,
            old_value,
            e.carried_over_amount,
            f"Carried-over days not used by {deadline:%d.%m.%Y} expired",
            user.employee_id,
        )
        items.append(_item(e, unused, "EXPIRED", f"Not used by {deadline:%d.%m.%Y}."))

    db.commit()
    return _report(year, items)
