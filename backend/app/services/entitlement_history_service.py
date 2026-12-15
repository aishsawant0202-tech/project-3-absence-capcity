"""Business logic for entitlement corrections, updates, carry-over and audit history
(Member 2, US-E06, US-E04 and US-E05).

record_change() is also used by US-E04 (update) and US-E05 (carry-over),
so every change to an entitlement ends up in the same history.
"""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import CurrentUser
from app.errors import ApiError, NOT_FOUND, VALIDATION_ERROR
from app.models import AbsenceEntitlement, EntitlementHistory, SystemRole
from app.models.entitlement_history import CHANGE_CARRY_OVER, CHANGE_CORRECTION, CHANGE_UPDATE
from app.schemas.entitlement_history import (
    CarryOverCreate,
    EntitlementAdjustmentCreate,
    EntitlementUpdate,
)

FORBIDDEN = "FORBIDDEN"
NO_TARGET_ENTITLEMENT = "NO_TARGET_ENTITLEMENT"
CARRY_OVER_EXISTS = "CARRY_OVER_EXISTS"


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

    # 2. Default: carry over everything that is left.
    amount = data.amount if data.amount is not None else remaining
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

    # 5. Take the days out of the old period, so they cannot be used twice.
    #    First from the allocation, the rest (if any) from its own carried-over days.
    #    For CARRY_OVER, old_value/new_value in the history are remaining days.
    take_from_allocated = min(amount, source.allocated_amount)
    source.allocated_amount -= take_from_allocated
    source.carried_over_amount -= amount - take_from_allocated
    record_change(
        db,
        source,
        CHANGE_CARRY_OVER,
        remaining,
        remaining - amount,
        f"Carried over to {next_period}",
        user.employee_id,
    )

    # 6. Add the days to the new period.
    old_value = target.carried_over_amount
    target.carried_over_amount = old_value + amount
    record_change(
        db,
        target,
        CHANGE_CARRY_OVER,
        old_value,
        target.carried_over_amount,
        data.reason or f"Carry-over from {source.leave_period}",
        user.employee_id,
    )
    db.commit()
    db.refresh(target)
    return target
