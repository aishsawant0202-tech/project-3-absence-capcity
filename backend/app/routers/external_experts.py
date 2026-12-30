"""External expert requests to Group 6 (Member 3, Sprint 3, US-S3-02).

- POST /api/v1/teams/{team_id}/external-expert-requests   Team Lead asks for experts for a gap
- GET  /api/v1/teams/{team_id}/external-expert-requests   Team Lead / HR: list with status
- POST /api/v1/external-expert-requests/{id}/retry        Team Lead: send again after a failure
- POST /api/v1/teams/{team_id}/external-expert-requests/refresh-status  status from Group 6 (US-S3-03)
- GET  /api/v1/external-experts/catalogue                 roles and levels from Group 6 (for the form)
- POST /api/v1/external-experts/sync-events               read Group 6's expert events (US-S3-01)
- GET  /api/v1/teams/{team_id}/external-experts           experts selected for the team (US-S3-01)
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, get_current_user, require_role
from app.errors import GROUP6_UNAVAILABLE, ApiError, ErrorResponse
from app.models import SystemRole
from app.schemas.external_expert import (
    EventSyncResult,
    ExternalExpertRead,
    ExternalExpertRequestCreate,
    ExternalExpertRequestRead,
    StatusRefreshResult,
)
from app.services import external_expert_events_service, external_expert_service, group6_client

router = APIRouter(tags=["External experts (Group 6)"])

_ERRORS = {
    400: {"model": ErrorResponse, "description": "VALIDATION_ERROR"},
    401: {"model": ErrorResponse, "description": "UNAUTHENTICATED"},
    403: {"model": ErrorResponse, "description": "FORBIDDEN: not the lead of this team"},
    404: {"model": ErrorResponse, "description": "NOT_FOUND"},
}


@router.post(
    "/api/v1/teams/{team_id}/external-expert-requests",
    response_model=list[ExternalExpertRequestRead],
    status_code=201,
    summary="Request external experts from Group 6 for a capacity gap (Team Lead)",
    description=(
        "The gap is split into positions of 1.0 and 0.5 FTE (one request each at Group 6). "
        "Each position is saved first and then sent. If Group 6 cannot be reached, the position "
        "stays NOT_SENT with `lastError` and can be sent again with the retry endpoint."
    ),
    responses={**_ERRORS, 409: {"model": ErrorResponse, "description": "TEAM_INACTIVE"}},
)
def create_external_expert_requests(
    team_id: int,
    data: ExternalExpertRequestCreate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return external_expert_service.create_requests(db, user, team_id, data)


@router.get(
    "/api/v1/teams/{team_id}/external-expert-requests",
    response_model=list[ExternalExpertRequestRead],
    summary="External expert requests of a team (Team Lead of the team, HR Admin)",
    responses=_ERRORS,
)
def list_external_expert_requests(
    team_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return external_expert_service.list_for_team(db, user, team_id)


@router.post(
    "/api/v1/teams/{team_id}/external-expert-requests/refresh-status",
    response_model=StatusRefreshResult,
    summary="Get the current status of the team's open requests from Group 6 (Team Lead, HR Admin)",
    description=(
        "Asks Group 6 (GET /api/requests/{requestId}) for every DRAFT, APPROVED or SENT request. "
        "Final statuses (REJECTED, ORDERED, CANCELLED) are not asked again. If Group 6 cannot "
        "answer, the old status stays and `message` says why."
    ),
    responses=_ERRORS,
)
def refresh_external_expert_statuses(
    team_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return external_expert_service.refresh_statuses(db, user, team_id)


@router.post(
    "/api/v1/external-expert-requests/{request_id}/retry",
    response_model=ExternalExpertRequestRead,
    summary="Send a NOT_SENT request to Group 6 again (Team Lead)",
    responses={**_ERRORS, 409: {"model": ErrorResponse, "description": "INVALID_STATUS: already sent"}},
)
def retry_external_expert_request(
    request_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return external_expert_service.retry(db, user, request_id)


@router.get(
    "/api/v1/external-experts/catalogue",
    summary="Roles and seniority levels from Group 6 (for the request form)",
    responses={503: {"model": ErrorResponse, "description": "GROUP6_UNAVAILABLE"}},
)
def get_group6_catalogue(
    user: CurrentUser = Depends(require_role(SystemRole.TEAM_LEAD, SystemRole.HR_ADMIN)),
):
    try:
        return group6_client.get_catalogue()
    except group6_client.Group6Error as error:
        raise ApiError(503, GROUP6_UNAVAILABLE, str(error))


# ---------- US-S3-01: experts selected by Group 6 ----------

@router.post(
    "/api/v1/external-experts/sync-events",
    response_model=EventSyncResult,
    summary="Get the expert events from Group 6 (Team Lead, HR Admin)",
    description=(
        "Reads GET /api/events?after_id=... at Group 6 and applies ExternalExpertSelected, "
        "ExternalExpertChanged and ExternalExpertCancelled for our requests. An event that was "
        "already processed (same idempotencyKey) is skipped. Selected experts add their FTE "
        "(from our request: 1.0 or 0.5) to the team capacity."
    ),
    responses={401: _ERRORS[401], 403: _ERRORS[403]},
)
def sync_group6_events(
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return external_expert_events_service.sync_events(db, user)


@router.get(
    "/api/v1/teams/{team_id}/external-experts",
    response_model=list[ExternalExpertRead],
    summary="External experts selected for a team (Team Lead of the team, HR Admin)",
    responses=_ERRORS,
)
def list_team_external_experts(
    team_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return external_expert_events_service.list_for_team(db, user, team_id)