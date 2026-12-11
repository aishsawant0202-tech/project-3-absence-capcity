"""Business logic for leave entitlements (Member 2, US-E02)."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import ApiError, NOT_FOUND, VALIDATION_ERROR
from app.models import AbsenceEntitlement, AbsenceType, Employee, EmployeeStatus
from app.schemas.entitlement import EntitlementCreate

ENTITLEMENT_EXISTS = "ENTITLEMENT_EXISTS"


def _ensure_not_duplicate(db: Session, data: EntitlementCreate) -> None:
    """Stop with 409 if this employee already has this type for this period."""
    query = select(AbsenceEntitlement.id).where(
        AbsenceEntitlement.employee_id == data.employee_id,
        AbsenceEntitlement.absence_type_id == data.absence_type_id,
        AbsenceEntitlement.leave_period == data.leave_period,
    )
    if db.scalar(query) is not None:
        raise ApiError(
            409,
            ENTITLEMENT_EXISTS,
            "This employee already has an entitlement for this absence type and period.",
        )


def create_entitlement(db: Session, data: EntitlementCreate) -> AbsenceEntitlement:
    """Allocate leave to an employee for one absence type and leave period."""

    # 1. The employee must exist and be active.
    employee = db.get(Employee, data.employee_id)
    if employee is None or employee.status != EmployeeStatus.ACTIVE:
        raise ApiError(404, NOT_FOUND, "Active employee not found.")

    # 2. The absence type must exist, be active and use entitlement.
    absence_type = db.get(AbsenceType, data.absence_type_id)
    if absence_type is None or not absence_type.is_active:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "Selected absence type does not exist or is inactive.",
        )
    if not absence_type.deducts_entitlement:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "This absence type does not use an entitlement balance.",
        )

    # 3. Only one entitlement per employee, type and period.
    _ensure_not_duplicate(db, data)

    # 4. Save it. Carried-over and used days start at 0.
    entitlement = AbsenceEntitlement(**data.model_dump())
    db.add(entitlement)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(
            409,
            ENTITLEMENT_EXISTS,
            "This employee already has an entitlement for this absence type and period.",
        ) from None
    db.refresh(entitlement)
    return entitlement