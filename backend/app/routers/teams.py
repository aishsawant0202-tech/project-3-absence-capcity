"""Team Management API (Member 2)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, get_current_user, require_lead_of_team, require_role
from app.errors import ErrorResponse
from app.schemas.capacity import TeamCapacityRead
from app.services import capacity_service, team_service
from app.models import SystemRole, Team
from app.schemas.team import (
    TeamCreate,
    TeamLeadUpdate,
    TeamMemberBrief,
    TeamMemberRead,
    TeamRead,
    TeamStatusUpdate,
    TeamUpdate,
)
from app.services import team_service


router = APIRouter(prefix="/api/v1/teams", tags=["Teams"])


@router.post(
    "",
    response_model=TeamRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a team (Team Lead only)",
    responses={
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR: missing or invalid field"},
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED: not logged in or unknown role"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN: not a Team Lead, or no active employee record"},
        409: {"model": ErrorResponse, "description": "TEAM_NAME_TAKEN or ALREADY_TEAM_LEAD"},
    },
)
def create_team(
    data: TeamCreate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(SystemRole.TEAM_LEAD)),
):
    return team_service.create_team(db, data, creator_employee_id=user.employee_id)


@router.get(
    "",
    response_model=list[TeamRead],
    summary="List all teams (all logged-in users)",
    description="Active and inactive teams, sorted by name. Only team fields, no employee details. "
                "`[]` when there are no teams. Searching by name happens in the frontend.",
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED: not logged in or unknown role"},
    },
)
def list_teams(
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),  # any role may see teams (contract: "all users")
):
    return team_service.list_teams(db)


@router.get(
    "/{team_id}",
    response_model=TeamRead,
    summary="Get one team (all logged-in users)",
    description="Active or inactive team by id.",
    responses={
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR: team id is not a number"},
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED: not logged in or unknown role"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND: no team with this id"},
    },
)
def get_team(
    team_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return team_service.get_team(db, team_id)


@router.get(
    "/{team_id}/employees",
    response_model=list[TeamMemberRead | TeamMemberBrief],
    summary="List a team's members (members of the team and HR Admin)",
    description="Sorted by last name; `[]` if the team has no members. HR Admin and the lead of this team "
                "get full details; other members get only `id` and `name` (API contract v2).",
    responses={
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR: team id is not a number"},
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED: not logged in or unknown role"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN: caller is not a member of this team or HR Admin"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND: no team with this id"},
    },
)
def list_team_members(
    team_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    team = team_service.get_team(db, team_id)  # 404 before 403: an unknown team is "not found" for everyone
    members, full_details = team_service.list_members(db, team, user)
    schema = TeamMemberRead if full_details else TeamMemberBrief
    return [schema.from_employee(e) for e in members]


_LEAD_ONLY_RESPONSES = {
    400: {"model": ErrorResponse, "description": "VALIDATION_ERROR: invalid field, unknown field, or team id is not a number"},
    401: {"model": ErrorResponse, "description": "UNAUTHENTICATED: not logged in or unknown role"},
    403: {"model": ErrorResponse, "description": "FORBIDDEN: caller is not the Team Lead of this team"},
    404: {"model": ErrorResponse, "description": "NOT_FOUND: no team with this id"},
}


@router.patch(
    "/{team_id}",
    response_model=TeamRead,
    summary="Edit a team (Team Lead of this team only)",
    description="Send only the fields to change: `name`, `description`, `minRequiredFte`. "
                "Status and team lead are changed elsewhere and are rejected here.",
    responses={**_LEAD_ONLY_RESPONSES, 409: {"model": ErrorResponse, "description": "TEAM_NAME_TAKEN: another team has this name"}},
)
def update_team(
    data: TeamUpdate,
    team: Team = Depends(require_lead_of_team),
    db: Session = Depends(get_db),
):
    return team_service.update_team(db, team, data)


@router.patch(
    "/{team_id}/status",
    response_model=TeamRead,
    summary="Close or reopen a team (HR Admin only)",
    description='Body `{"status": "ACTIVE"}` or `{"status": "INACTIVE"}`. Teams are never deleted.\n\n'
                "**INACTIVE** (close, e.g. after a merge): only when no active employee besides the lead is "
                "left. The lead is released: the team has no lead any more and their role becomes EMPLOYEE.\n\n"
                "**ACTIVE** (reopen): the team needs an active lead, so assign one first with `PATCH /{team_id}/lead`.",
    responses={
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR: invalid or unknown field, or team id is not a number"},
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED: not logged in"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN: not HR Admin"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND: no team with this id"},
        409: {"model": ErrorResponse, "description": "TEAM_HAS_ACTIVE_MEMBERS (closing) or TEAM_HAS_NO_ACTIVE_LEAD (reopening)"},
    },
)
def set_team_status(
    team_id: int,
    data: TeamStatusUpdate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(SystemRole.HR_ADMIN)),
):
    team = team_service.get_team(db, team_id)
    return team_service.set_status(db, team, data.status)


@router.patch(
    "/{team_id}/lead",
    response_model=TeamRead,
    summary="Assign a new team lead (HR Admin only)",
    description='Body `{"teamLeadEmployeeId": 7}`. Replaces the current lead; a lead cannot be removed. '
                "The new lead is moved into the team and gets the TEAM_LEAD role; the old lead stays an "
                "active member of the team and gets the EMPLOYEE role.",
    responses={
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR: missing, null or unknown field, or id is not a number"},
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED: not logged in"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN: not HR Admin"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND: no team or no employee with this id"},
        409: {"model": ErrorResponse, "description": "LEAD_NOT_ELIGIBLE or ALREADY_TEAM_LEAD"},
    },
)
def assign_team_lead(
    team_id: int,
    data: TeamLeadUpdate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(SystemRole.HR_ADMIN)),
):
    team = team_service.get_team(db, team_id)
    return team_service.assign_lead(db, team, data.team_lead_employee_id)


@router.get(
    "/{team_id}/capacity",
    response_model=TeamCapacityRead,
    summary="Get baseline team capacity (all logged-in users)",
    description=(
        "Returns the team's baseline capacity in FTE. "
        "Only active employees whose employment dates include today are counted. "
        "Approved absences are not deducted in this summary."
    ),
    responses={
        400: {
            "model": ErrorResponse,
            "description": "VALIDATION_ERROR: team id is not a number",
        },
        401: {
            "model": ErrorResponse,
            "description": "UNAUTHENTICATED: not logged in",
        },
        404: {
            "model": ErrorResponse,
            "description": "NOT_FOUND: no team with this id",
        },
    },
)
def get_team_capacity(
    team_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return capacity_service.calculate_team_capacity(db, team_id)
