"""Business logic for leave entitlements (Member 2, US-E02 and US-E03)."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.dependencies import CurrentUser
from app.errors import ApiError, NOT_FOUND, VALIDATION_ERROR
from app.models import AbsenceEntitlement, AbsenceType, Employee, EmployeeStatus, SystemRole
from app.schemas.entitlement import EntitlementCreate

ENTITLEMENT_EXISTS = "ENTITLEMENT_EXISTS"
FORBIDDEN = "FORBIDDEN"


# ===================== US-E02: allocate =====================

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


# ===================== US-E03: view balance =====================

def list_entitlements(
    db: Session,
    employee_id: int | None = None,
    absence_type_id: int | None = None,
    leave_period: int | None = None,
) -> list[AbsenceEntitlement]:
    """Return entitlements, newest period first. Filters are optional."""
    query = select(AbsenceEntitlement).order_by(
        AbsenceEntitlement.leave_period.desc(),
        AbsenceEntitlement.employee_id,
        AbsenceEntitlement.absence_type_id,
    )
    if employee_id is not None:
        query = query.where(AbsenceEntitlement.employee_id == employee_id)
    if absence_type_id is not None:
        query = query.where(AbsenceEntitlement.absence_type_id == absence_type_id)
    if leave_period is not None:
        query = query.where(AbsenceEntitlement.leave_period == leave_period)
    return list(db.scalars(query).all())


def get_employee_entitlements(
    db: Session,
    user: CurrentUser,
    employee_id: int,
    leave_period: int | None = None,
) -> list[AbsenceEntitlement]:
    """HR Admin may see anyone. Everyone else may see only their own balance."""

    # 1. Only HR Admin or the employee themself.
    if user.role != SystemRole.HR_ADMIN and user.employee_id != employee_id:
        raise ApiError(403, FORBIDDEN, "You can only view your own entitlements.")

    # 2. The employee must exist.
    if db.get(Employee, employee_id) is None:
        raise ApiError(404, NOT_FOUND, "Employee not found.")

    return list_entitlements(db, employee_id=employee_id, leave_period=leave_period)
