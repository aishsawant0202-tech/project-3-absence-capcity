"""Blackout period API (Member 2, US-E07)."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, get_current_user, require_role
from app.models import SystemRole
from app.schemas.blackout_period import (
    BlackoutPeriodCreate,
    BlackoutPeriodRead,
    BlackoutPeriodStatusUpdate,
    BlackoutPeriodUpdate,
)
from app.services import blackout_period_service


router = APIRouter(prefix="/api/v1/blackout-periods", tags=["Blackout Periods"])


# ---------- Read (any logged-in user) ----------

@router.get(
    "",
    response_model=list[BlackoutPeriodRead],
    summary="List blackout periods (any logged-in user)",
    description="With `teamId`, returns that team's periods plus the ones for all teams. "
                "`includeInactive=true` also returns deactivated periods.",
)
def list_blackout_periods(
    team_id: int | None = Query(default=None, alias="teamId"),
    include_inactive: bool = Query(default=False, alias="includeInactive"),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return blackout_period_service.list_blackout_periods(
        db, team_id=team_id, include_inactive=include_inactive
    )


@router.get(
    "/{period_id}",
    response_model=BlackoutPeriodRead,
    summary="Get one blackout period (any logged-in user)",
)
def get_blackout_period(
    period_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return blackout_period_service.get_blackout_period(db, period_id)


# ---------- Change (HR Admin only) ----------

@router.post(
    "",
    response_model=BlackoutPeriodRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a blackout period (HR Admin only)",
    description="Leave `teamId` empty for a blackout that applies to all teams.",
)
def create_blackout_period(
    data: BlackoutPeriodCreate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(SystemRole.HR_ADMIN)),
):
    return blackout_period_service.create_blackout_period(db, data)


@router.put(
    "/{period_id}",
    response_model=BlackoutPeriodRead,
    summary="Edit a blackout period (HR Admin only)",
)
def update_blackout_period(
    period_id: int,
    data: BlackoutPeriodUpdate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(SystemRole.HR_ADMIN)),
):
    return blackout_period_service.update_blackout_period(db, period_id, data)


@router.patch(
    "/{period_id}/status",
    response_model=BlackoutPeriodRead,
    summary="Activate or deactivate a blackout period (HR Admin only)",
)
def set_blackout_period_status(
    period_id: int,
    data: BlackoutPeriodStatusUpdate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(SystemRole.HR_ADMIN)),
):
    return blackout_period_service.set_blackout_period_status(db, period_id, data)
