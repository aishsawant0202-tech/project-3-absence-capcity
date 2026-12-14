
"""API routes for the team absence calendar."""

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, get_current_user
from app.errors import ErrorResponse
from app.schemas.capacity_calendar import TeamAbsenceCalendarRead
from app.services.capacity_calendar_service import get_team_absence_calendar


router = APIRouter(
    prefix="/api/v1/teams",
    tags=["Team Capacity Calendar"],
)


@router.get(
    "/{team_id}/absences",
    response_model=TeamAbsenceCalendarRead,
    response_model_exclude_none=True,
    summary="Get team absence calendar",
    description="Returns approved team absences for a specified date range.",
    responses={
        400: {"model": ErrorResponse},
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
)
def get_team_absences(
    team_id: int,
    start_date: date = Query(...),
    end_date: date = Query(...),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return get_team_absence_calendar(
        db=db,
        team_id=team_id,
        start_date=start_date,
        end_date=end_date,
        caller=user,
    )
