"""Business rules for team capacity and approved absences."""
from datetime import date, timedelta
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
    AbsenceType,
)
from app.services.public_holidays import is_working_day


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


def get_team_daily_capacity(
    db: Session,
    team_id: int,
    period_start: date,
    period_end: date,
) -> list[dict]:
    """Calculate available team capacity for each Hesse working day.

    Approved absences whose types affect capacity reduce availability
    by the absent employee's FTE. An employee is deducted at most
    once per day, even if absence records overlap.

    External experts from Group 6 (US-S3-01) add their FTE on the days
    of their assignment (external_fte).
    """
    from app.services.external_expert_events_service import counted_experts, external_fte_on

    if period_end < period_start:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "Period end date must not be before period start date.",
        )

    team = db.get(Team, team_id)
    if team is None:
        raise ApiError(404, NOT_FOUND, "Team not found.")

    # Get active employees whose employment overlaps the requested period.
    employee_stmt = select(Employee).where(
        Employee.team_id == team_id,
        Employee.status == EmployeeStatus.ACTIVE,
        Employee.start_date <= period_end,
        (Employee.end_date.is_(None)) | (Employee.end_date >= period_start),
    )

    employees = list(db.scalars(employee_stmt).all())

    # Retrieve approved absences overlapping the requested period.
    absence_stmt = (
        select(
            AbsenceRequest.employee_id,
            AbsenceRequest.start_date,
            AbsenceRequest.end_date,
        )
        .join(Employee, AbsenceRequest.employee_id == Employee.id)
        .join(AbsenceType, AbsenceRequest.absence_type_id == AbsenceType.id)
        .where(
            Employee.team_id == team_id,
            AbsenceRequest.status == AbsenceRequestStatus.APPROVED,
            AbsenceRequest.start_date <= period_end,
            AbsenceRequest.end_date >= period_start,
            AbsenceType.affects_capacity.is_(True),
        )
    )

    absences = list(db.execute(absence_stmt).all())
    external_experts = counted_experts(db, team_id, period_start, period_end)

    daily_results = []
    current_date = period_start

    while current_date <= period_end:
        # Only Monday to Friday are working days.
        if is_working_day(current_date):

            # Employees must be employed and active on this specific day.
            eligible_employees = {
                employee.id: employee
                for employee in employees
                if employee.start_date <= current_date
                and (
                    employee.end_date is None
                    or employee.end_date >= current_date
                )
            }

            baseline_fte = sum(
                (
                    employee.working_time_share
                    for employee in eligible_employees.values()
                ),
                Decimal("0.00"),
            )

            # Find employees with approved absences on this date.
            absent_employee_ids = {
                absence.employee_id
                for absence in absences
                if absence.start_date <= current_date
                and absence.end_date >= current_date
                and absence.employee_id in eligible_employees
            }

            # Deduct each absent employee's FTE only once.
            absent_fte = sum(
                (
                    eligible_employees[employee_id].working_time_share
                    for employee_id in absent_employee_ids
                ),
                Decimal("0.00"),
            )

            external_fte = external_fte_on(external_experts, current_date)
            available_fte = baseline_fte - absent_fte + external_fte
            capacity_gap_fte = available_fte - team.min_required_fte

            daily_results.append({
                "date": current_date,
                "baseline_fte": baseline_fte,
                "absent_fte": absent_fte,
                "external_fte": external_fte,
                "available_fte": available_fte,
                "min_required_fte": team.min_required_fte,
                "capacity_gap_fte": capacity_gap_fte,
                "active_employee_count": len(eligible_employees),
                "absent_employee_count": len(absent_employee_ids),
            })

        current_date += timedelta(days=1)

    return daily_results