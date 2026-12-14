
"""Service for retrieving team absence calendar entries."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ApiError, NOT_FOUND, VALIDATION_ERROR, FORBIDDEN
from app.models import (
    AbsenceRequest,
    AbsenceRequestStatus,
    AbsenceType,
    Employee,
    SystemRole,
    Team,
)
from app.dependencies import CurrentUser


def get_team_absence_calendar(
    db: Session,
    team_id: int,
    start_date: date,
    end_date: date,
    caller: CurrentUser,
):
    """Return approved absences for a team with role-based field visibility."""

    if end_date < start_date:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "End date must not be before start date.",
        )

    team = db.get(Team, team_id)

    if team is None:
        raise ApiError(404, NOT_FOUND, "Team not found.")

    is_hr = caller.role == SystemRole.HR_ADMIN

    # Only HR administrators and members of this team may access its calendar.
    if not is_hr:
        caller_employee = db.get(Employee, caller.employee_id)

        if caller_employee is None or caller_employee.team_id != team.id:
            raise ApiError(
                403,
                FORBIDDEN,
                "Only team members and HR administrators can view this calendar.",
            )

    # Team leads and HR administrators may see the absence category.
    can_see_absence_type = (
        is_hr or team.team_lead_employee_id == caller.employee_id
    )

    statement = (
        select(AbsenceRequest, Employee, AbsenceType)
        .join(Employee, AbsenceRequest.employee_id == Employee.id)
        .join(AbsenceType, AbsenceRequest.absence_type_id == AbsenceType.id)
        .where(
            Employee.team_id == team_id,
            AbsenceRequest.status == AbsenceRequestStatus.APPROVED,
            AbsenceRequest.start_date <= end_date,
            AbsenceRequest.end_date >= start_date,
        )
        .order_by(
            AbsenceRequest.start_date,
            Employee.last_name,
            Employee.first_name,
        )
    )

    results = db.execute(statement).all()

    entries = []

    for absence, employee, absence_type in results:
        entry = {
            "employee_id": employee.id,
            "display_name": f"{employee.first_name} {employee.last_name}",
            "start_date": absence.start_date,
            "end_date": absence.end_date,
            "availability": "ABSENT",
        }

        if can_see_absence_type:
            entry["absence_type"] = absence_type.name

        entries.append(entry)

    return {
        "team_id": team.id,
        "entries": entries,
    }
