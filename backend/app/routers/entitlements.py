"""Leave entitlement API for HR Admin (Member 2, US-E02)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, require_role
from app.models import SystemRole
from app.schemas.entitlement import EntitlementCreate, EntitlementRead
from app.services import entitlement_service


router = APIRouter(prefix="/api/v1/entitlements", tags=["Entitlements"])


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