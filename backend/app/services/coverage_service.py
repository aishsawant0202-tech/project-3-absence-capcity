
"""Business rules for coverage plan management (US-CAP-06)."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.dependencies import CurrentUser
from app.errors import (
    FORBIDDEN,
    INVALID_STATUS,
    NOT_FOUND,
    TEAM_INACTIVE,
    VALIDATION_ERROR,
    ApiError,
)
from app.models import (
    AbsenceRequest,
    AbsenceRequestStatus,
    CoveragePlan,
    CoveragePlanStatus,
    Employee,
    EmployeeStatus,
    SystemRole,
    Team,
    TeamStatus,
)
from app.schemas.coverage import CoveragePlanCreate


def _get_team(db: Session, team_id: int) -> Team:
    team = db.get(Team, team_id)
    if team is None:
        raise ApiError(404, NOT_FOUND, "Team not found.")
    return team


def _require_team_lead(
    db: Session,
    user: CurrentUser,
    team_id: int,
) -> Team:
    """Only the designated lead of the requested team may manage its coverage."""
    team = _get_team(db, team_id)

    if (
        user.role != SystemRole.TEAM_LEAD
        or team.team_lead_employee_id != user.employee_id
    ):
        raise ApiError(
            403,
            FORBIDDEN,
            "Only the team lead of this team can manage coverage plans.",
        )

    return team


def _get_absence(db: Session, absence_id: int) -> AbsenceRequest:
    absence = db.get(AbsenceRequest, absence_id)

    if absence is None:
        raise ApiError(404, NOT_FOUND, "Absence request not found.")

    return absence


def _check_substitute(
    db: Session,
    absence: AbsenceRequest,
    team_id: int,
    substitute_id: int,
    start: date,
    end: date,
) -> None:
    """Check that the substitute is eligible and available for the full period."""

    if substitute_id == absence.employee_id:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "An employee cannot be their own substitute.",
        )

    substitute = db.get(Employee, substitute_id)

    if substitute is None or substitute.status != EmployeeStatus.ACTIVE:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "Selected substitute employee does not exist or is inactive.",
        )

    if substitute.team_id != team_id:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "Substitute employee must belong to the specified team.",
        )

    if substitute.start_date > start or (
        substitute.end_date is not None and substitute.end_date < end
    ):
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "Substitute employee is not employed throughout the coverage period.",
        )

    overlapping_absence = db.scalars(
        select(AbsenceRequest).where(
            AbsenceRequest.employee_id == substitute_id,
            AbsenceRequest.status == AbsenceRequestStatus.APPROVED,
            AbsenceRequest.start_date <= end,
            AbsenceRequest.end_date >= start,
            AbsenceRequest.id != absence.id,
        )
    ).first()

    if overlapping_absence is not None:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "The substitute is absent during the coverage period.",
        )


def create_coverage_plan(
    db: Session,
    user: CurrentUser,
    data: CoveragePlanCreate,
) -> CoveragePlan:
    """Create a coverage plan for an approved absence."""

    team = _require_team_lead(db, user, data.team_id)

    if team.status != TeamStatus.ACTIVE:
        raise ApiError(
            409,
            TEAM_INACTIVE,
            "Coverage plans cannot be created for an inactive team.",
        )

    absence = _get_absence(db, data.absence_id)

    if absence.status != AbsenceRequestStatus.APPROVED:
        raise ApiError(
            409,
            INVALID_STATUS,
            "A coverage plan can only be created for an approved absence.",
        )

    absent_employee = db.get(Employee, absence.employee_id)

    if absent_employee is None or absent_employee.team_id != team.id:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "The absence does not belong to the specified team.",
        )

    if (
        data.start_date < absence.start_date
        or data.end_date > absence.end_date
    ):
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "Coverage dates must fall within the approved absence period.",
        )

    _check_substitute(
        db,
        absence,
        team.id,
        data.substitute_employee_id,
        data.start_date,
        data.end_date,
    )

    plan = CoveragePlan(
        team_id=team.id,
        absence_id=absence.id,
        substitute_employee_id=data.substitute_employee_id,
        start_date=data.start_date,
        end_date=data.end_date,
        notes=data.notes,
        status=CoveragePlanStatus.PLANNED,
    )

    db.add(plan)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(
            409,
            VALIDATION_ERROR,
            "The coverage plan could not be saved because of a data conflict.",
        )

    db.refresh(plan)
    return plan


def get_coverage_plan(
    db: Session,
    user: CurrentUser,
    plan_id: int,
) -> CoveragePlan:
    """Retrieve one coverage plan, restricted to its team's lead."""

    plan = db.get(CoveragePlan, plan_id)

    if plan is None:
        raise ApiError(404, NOT_FOUND, "Coverage plan not found.")

    _require_team_lead(db, user, plan.team_id)
    return plan


def list_team_coverage_plans(
    db: Session,
    user: CurrentUser,
    team_id: int,
) -> list[CoveragePlan]:
    """List coverage plans belonging to a team."""

    _require_team_lead(db, user, team_id)

    return list(
        db.scalars(
            select(CoveragePlan)
            .where(CoveragePlan.team_id == team_id)
            .order_by(CoveragePlan.start_date, CoveragePlan.id)
        ).all()
    )
