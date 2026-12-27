
"""API endpoint for the Employee Capacity Forecast interface."""

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, require_team_lead_or_hr
from app.errors import ErrorResponse
from app.schemas.employee_capacity_forecast import (
    EmployeeCapacityForecastRead,
    EmployeeCapacityForecastV2Read,
)

from app.services.employee_capacity_forecast_service import (
    get_employee_capacity_forecast,
     get_employee_capacity_forecast_v2,
)

router = APIRouter(
    prefix="/api/v1/integrations/employee-capacity",
    tags=["Employee Capacity Forecast"],
)


@router.get(
    "/teams/{team_id}",
    response_model=EmployeeCapacityForecastRead,
    summary="Get employee capacity forecast",
    description=(
        "Provides approved absence information and daily team capacity "
        "impact for the selected date range. Does not expose absence reasons."
    ),
    responses={
        400: {"model": ErrorResponse},
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
)
def get_employee_capacity_forecast_endpoint(
    team_id: int,
    start_date: date = Query(...),
    end_date: date = Query(...),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_team_lead_or_hr),
):

    return get_employee_capacity_forecast(
    db=db,
    team_id=team_id,
    period_start=start_date,
    period_end=end_date,
)
@router.get(
    "/v2/teams/{team_id}",
    response_model=EmployeeCapacityForecastV2Read,
    summary="Get pseudonymized employee capacity forecast",
    description=(
        "Provides approved absence information and daily team capacity "
        "impact with pseudonymized employee identifiers."
    ),
    responses={
        400: {"model": ErrorResponse},
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
)
def get_employee_capacity_forecast_v2_endpoint(
    team_id: int,
    start_date: date = Query(...),
    end_date: date = Query(...),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_team_lead_or_hr),
):
    return get_employee_capacity_forecast_v2(
        db=db,
        team_id=team_id,
        period_start=start_date,
        period_end=end_date,
    )