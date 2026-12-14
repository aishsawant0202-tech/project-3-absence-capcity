"""Business logic for entitlement corrections, updates and audit history (Member 2, US-E06 and US-E04).

record_change() is also used by US-E04 (update) and US-E05 (carry-over),
so every change to an entitlement ends up in the same history.
"""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import CurrentUser
from app.errors import ApiError, NOT_FOUND, VALIDATION_ERROR
from app.models import AbsenceEntitlement, EntitlementHistory, SystemRole
from app.models.entitlement_history import CHANGE_CORRECTION, CHANGE_UPDATE
from app.schemas.entitlement_history import EntitlementAdjustmentCreate, EntitlementUpdate

FORBIDDEN = "FORBIDDEN"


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
