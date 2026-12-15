"""Special leave API (Member 2, US-E08)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, require_role
from app.models import SystemRole
from app.schemas.special_leave import SpecialLeaveCreate, SpecialLeaveRead
from app.services import special_leave_service


router = APIRouter(prefix="/api/v1/special-leaves", tags=["Special Leave"])


@router.post(
    "",
    response_model=SpecialLeaveRead,
    status_code=status.HTTP_201_CREATED,
    summary="Grant special leave to an employee (HR Admin only)",
    description="For example wedding, birth of a child or bereavement. "
                "Use an absence type that does NOT deduct entitlement. "
                "The absence is approved immediately and does not reduce the annual leave.",
)
def grant_special_leave(
    data: SpecialLeaveCreate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(SystemRole.HR_ADMIN)),
):
    return special_leave_service.grant_special_leave(db, user, data)
