"""In-app notifications (Member 3, AP-05). Every user sees only their own."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, get_current_user
from app.errors import ErrorResponse
from app.schemas.approval import NotificationRead
from app.services import approval_service

router = APIRouter(prefix="/api/v1/notifications", tags=["Notifications"])


@router.get(
    "",
    response_model=list[NotificationRead],
    summary="My notifications, newest first",
    description="Approval and rejection of my absence requests. Only the status and the dates, never the reason.",
    responses={401: {"model": ErrorResponse, "description": "UNAUTHENTICATED: not logged in"}},
)
def list_notifications(
    unread_only: bool = Query(default=False, alias="unreadOnly"),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return approval_service.list_notifications(db, user, unread_only)


@router.patch(
    "/{notification_id}/read",
    response_model=NotificationRead,
    summary="Mark one of my notifications as read",
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED: not logged in"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND: no such notification of mine"},
    },
)
def mark_read(
    notification_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return approval_service.mark_notification_read(db, user, notification_id)
