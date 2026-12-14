"""Entitlement correction and history API (Member 2, US-E06)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, get_current_user, require_role
from app.models import SystemRole
from app.schemas.entitlement_history import (
    EntitlementAdjustmentCreate,
    EntitlementHistoryRead,
)
from app.services import entitlement_history_service


router = APIRouter(prefix="/api/v1/entitlements", tags=["Entitlement History"])


@router.post(
    "/{entitlement_id}/adjustments",
    response_model=EntitlementHistoryRead,
    status_code=status.HTTP_201_CREATED,
    summary="Correct an entitlement with a reason (HR Admin only)",
    description="`amount` is the difference: positive adds days, negative removes days. "
                "Every correction is saved in the history.",
)
def create_adjustment(
    entitlement_id: int,
    data: EntitlementAdjustmentCreate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(SystemRole.HR_ADMIN)),
):
    return entitlement_history_service.create_adjustment(db, user, entitlement_id, data)


@router.get(
    "/{entitlement_id}/history",
    response_model=list[EntitlementHistoryRead],
    summary="View the change history of an entitlement (HR Admin, or the employee themself)",
)
def list_history(
    entitlement_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return entitlement_history_service.list_history(db, user, entitlement_id)
