
"""Business rules for baseline team capacity (Member 4 – Capacity Management)."""

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import NOT_FOUND, ApiError
from app.models import Employee, EmployeeStatus, Team


def calculate_team_capacity(
    db: Session,
    team_id: int,
    as_of: date | None = None,
) -> dict:
    """Calculate the current baseline capacity of a team.

    Eligible employees must:
    - belong to the requested team;
    - have ACTIVE status;
    - have started on or before the calculation date;
    - have no end date, or an end date on or after the calculation date.

    Approved absences and other capacity deductions are not included here.
    """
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
