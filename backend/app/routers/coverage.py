
"""API routes for coverage plan management (US-CAP-06)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, get_current_user
from app.errors import ErrorResponse
from app.schemas.coverage import CoveragePlanCreate, CoveragePlanRead
from app.services import coverage_service


router = APIRouter(tags=["Coverage Management"])


@router.post(
    "/api/v1/coverage-plans",
    response_model=CoveragePlanRead,
    status_code=201,
    summary="Create coverage plan",
    description="Creates a coverage plan for an approved team absence. Team Lead only.",
    responses={
        400: {"model": ErrorResponse},
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
)
def create_coverage_plan(
    data: CoveragePlanCreate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return coverage_service.create_coverage_plan(db, user, data)


@router.get(
    "/api/v1/coverage-plans/{plan_id}",
    response_model=CoveragePlanRead,
    summary="Get coverage plan",
    description="Retrieves a coverage plan. Only the designated Team Lead can access it.",
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
)
def get_coverage_plan(
    plan_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return coverage_service.get_coverage_plan(db, user, plan_id)


@router.get(
    "/api/v1/teams/{team_id}/coverage-plans",
    response_model=list[CoveragePlanRead],
    summary="List team coverage plans",
    description="Lists coverage plans for a team. Only the designated Team Lead can access them.",
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
)
def list_team_coverage_plans(
    team_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return coverage_service.list_team_coverage_plans(db, user, team_id)
