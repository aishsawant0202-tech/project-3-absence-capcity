"""Leave entitlement API (Member 2, US-E02 and US-E03)."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, get_current_user, require_role
from app.models import SystemRole
from app.schemas.entitlement import EntitlementCreate, EntitlementRead
from app.services import entitlement_service


router = APIRouter(prefix="/api/v1/entitlements", tags=["Entitlements"])


# ===================== US-E02: allocate =====================

@router.post(
    "",
    response_model=EntitlementRead,
    status_code=status.HTTP_201_CREATED,
    summary="Allocate leave to an employee (HR Admin only)",
)
def create_entitlement(
    data: EntitlementCreate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(SystemRole.HR_ADMIN)),
):
    return entitlement_service.create_entitlement(db, data)


# ===================== US-E03: view balance =====================

@router.get(
    "",
    response_model=list[EntitlementRead],
    summary="List entitlements with optional filters (HR Admin only)",
)
def list_entitlements(
    employee_id: int | None = Query(default=None, alias="employeeId"),
    absence_type_id: int | None = Query(default=None, alias="absenceTypeId"),
    leave_period: int | None = Query(default=None, alias="leavePeriod"),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(SystemRole.HR_ADMIN)),
):
    return entitlement_service.list_entitlements(
        db,
        employee_id=employee_id,
        absence_type_id=absence_type_id,
        leave_period=leave_period,
    )


@router.get(
    "/employee/{employee_id}",
    response_model=list[EntitlementRead],
    summary="View one employee's balance (HR Admin, or the employee themself)",
)
def get_employee_entitlements(
    employee_id: int,
    leave_period: int | None = Query(default=None, alias="leavePeriod"),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return entitlement_service.get_employee_entitlements(
        db, user, employee_id, leave_period=leave_period
    )
