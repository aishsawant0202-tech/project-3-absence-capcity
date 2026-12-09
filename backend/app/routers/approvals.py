"""Approval Management API (Member 3, Module 2): Team Leads and HR Admin decide absence requests.

Paths follow the work division v1.1 (open point 1, agreed 09.12.2026).
/pending and /history are declared before /{request_id}, otherwise FastAPI would read them as an id.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, get_current_user, require_role
from app.errors import ErrorResponse
from app.models import SystemRole
from app.schemas.approval import (
    ApprovalDecisionRead,
    ApprovalDetailRead,
    ApprovalHistoryRead,
    ApproveRequest,
    PendingApprovalRead,
    RejectRequest,
)
from app.services import approval_service

router = APIRouter(prefix="/api/v1/approvals", tags=["Approvals"])

_approver = require_role(SystemRole.TEAM_LEAD, SystemRole.HR_ADMIN)

_AUTH = {
    401: {"model": ErrorResponse, "description": "UNAUTHENTICATED: not logged in"},
    403: {"model": ErrorResponse, "description": "FORBIDDEN: not the approver of this request (or an Employee)"},
}


# ===================== AP-01 =====================

@router.get(
    "/pending",
    response_model=list[PendingApprovalRead],
    summary="Pending requests I may decide (Team Lead: my team; HR Admin: Team Leads' requests)",
    description="Oldest first. A Team Lead never sees their own request; it goes to HR Admin. "
                "HR Admin also gets requests of employees without a team or whose team has no active lead.",
    responses=_AUTH,
)
def list_pending(db: Session = Depends(get_db), user: CurrentUser = Depends(_approver)):
    return approval_service.list_pending(db, user)


# ===================== AP-05 =====================

@router.get(
    "/history",
    response_model=list[ApprovalHistoryRead],
    summary="Recorded decisions (Employee: own requests; Team Lead: own decisions and team; HR Admin: all)",
    responses={401: _AUTH[401]},
)
def list_history(db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    return approval_service.list_history(db, user)


# ===================== AP-02 =====================

@router.get(
    "/{request_id}",
    response_model=ApprovalDetailRead,
    summary="Review one request with team capacity and substitute options",
    description="For the approver (or whoever decided it). `capacity`: per working day, available FTE now and "
                "if this request is approved; null when the requester has no team. Remaining entitlement "
                "will be added when Member 2's entitlement service exists.",
    responses={**_AUTH, 404: {"model": ErrorResponse, "description": "NOT_FOUND: no request with this id"}},
)
def get_approval(request_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(_approver)):
    return approval_service.get_detail(db, user, request_id)


# ===================== AP-03 / AP-04 =====================

_DECIDE_RESPONSES = {
    **_AUTH,
    400: {"model": ErrorResponse, "description": "VALIDATION_ERROR: missing reason, invalid substitute"},
    404: {"model": ErrorResponse, "description": "NOT_FOUND: no request with this id"},
    409: {"model": ErrorResponse, "description": "INVALID_STATUS: request is not pending (already decided or cancelled)"},
}


@router.patch(
    "/{request_id}/approve",
    response_model=ApprovalDecisionRead,
    summary="Approve a pending request",
    description='Body optional: `{"comment": "...", "substituteEmployeeId": 7}`. Send `substituteEmployeeId` to '
                "replace the substitute (same team, active, not absent then); both old and new are recorded.",
    responses=_DECIDE_RESPONSES,
)
def approve(
    request_id: int,
    data: ApproveRequest | None = None,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(_approver),
):
    return approval_service.approve(db, user, request_id, data)


@router.patch(
    "/{request_id}/reject",
    response_model=ApprovalDecisionRead,
    summary="Reject a pending request (reason required)",
    description='Body `{"reason": "..."}`.',
    responses=_DECIDE_RESPONSES,
)
def reject(
    request_id: int,
    data: RejectRequest,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(_approver),
):
    return approval_service.reject(db, user, request_id, data)
