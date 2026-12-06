
"""Business rules for team capacity and approved absences."""

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ApiError, NOT_FOUND, VALIDATION_ERROR
from app.models import (
    AbsenceRequest,
    AbsenceRequestStatus,
    Employee,
    EmployeeStatus,
    Team,
)


def calculate_team_capacity(
    db: Session,
    team_id: int,
    as_of: date | None = None,
) -> dict:
    """Calculate the current baseline capacity of a team."""
    calculation_date = as_of or date.today()

    team = db.get(Team, team_id)
    if team is None:
        raise ApiError(404, NOT_FOUND, "Team not found.")

    stmt = select(Employee.working_time_share).where(
        Employee.team_id == team_id,
        Employee.status == EmployeeStatus.ACTIVE,
        Employee.start_date <= calculation_date,
        (Employee.end_date.is_(None)) | (Employee.end_date >= calculation_date),
    )

    eligible_fte_values = list(db.scalars(stmt))

    assigned_fte = sum(eligible_fte_values, Decimal("0.00"))
    active_employee_count = len(eligible_fte_values)
    capacity_gap_fte = assigned_fte - team.min_required_fte

    return {
        "team_id": team.id,
        "team_name": team.name,
        "min_required_fte": team.min_required_fte,
        "assigned_fte": assigned_fte,
        "capacity_gap_fte": capacity_gap_fte,
        "active_employee_count": active_employee_count,
    }


def get_team_approved_absences(
    db: Session,
    team_id: int,
    period_start: date,
    period_end: date,
) -> list[AbsenceRequest]:
    """Retrieve approved absence requests overlapping a team's date range."""

    if period_end < period_start:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "Period end date must not be before period start date.",
        )

    team = db.get(Team, team_id)
    if team is None:
        raise ApiError(404, NOT_FOUND, "Team not found.")

    stmt = (
        select(AbsenceRequest)
        .join(Employee, AbsenceRequest.employee_id == Employee.id)
        .where(
            Employee.team_id == team_id,
            AbsenceRequest.status == AbsenceRequestStatus.APPROVED,
            AbsenceRequest.start_date <= period_end,
            AbsenceRequest.end_date >= period_start,
        )
        .order_by(
            AbsenceRequest.start_date,
            AbsenceRequest.end_date,
            AbsenceRequest.id,
        )
    )

    return list(db.scalars(stmt).all())
