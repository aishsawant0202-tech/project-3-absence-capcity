
"""Business logic for the Employee Capacity Forecast interface."""

from datetime import date

from sqlalchemy.orm import Session

from app.models import Employee
from app.schemas.employee_capacity_forecast import (
    EmployeeCapacityAbsenceRead,
    DailyEmployeeCapacityRead,
    EmployeeCapacityForecastRead,
)
from app.services.capacity_service import (
    get_team_approved_absences,
    get_team_daily_capacity,
)


def get_employee_capacity_forecast(
    db: Session,
    team_id: int,
    period_start: date,
    period_end: date,
) -> EmployeeCapacityForecastRead:
    """Return approved absence and daily capacity impact for a team."""

    if period_end < period_start:
        from app.errors import ApiError, VALIDATION_ERROR

        raise ApiError(
            400,
            VALIDATION_ERROR,
            "Period end date must not be before period start date.",
        )

    # Reuse the existing capacity calculation logic.
    approved_absences = get_team_approved_absences(
        db, team_id, period_start, period_end
    )

    daily_results = get_team_daily_capacity(
        db, team_id, period_start, period_end
    )

    absence_records = []

    for absence in approved_absences:
        employee = db.get(Employee, absence.employee_id)

        if employee is None:
            continue

        absence_records.append(
            EmployeeCapacityAbsenceRead(
                absence_id=absence.id,
                employee_id=employee.id,
                team_id=team_id,
                status=absence.status.value,
                start_date=absence.start_date,
                end_date=absence.end_date,
                fte_impact=employee.working_time_share,
            )
        )

    daily_records = [
        DailyEmployeeCapacityRead(**item)
        for item in daily_results
    ]

    return EmployeeCapacityForecastRead(
        team_id=team_id,
        period_start=period_start,
        period_end=period_end,
        absences=absence_records,
        daily_capacity=daily_records,
    )
