from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, get_current_user
from app.errors import ErrorResponse
from app.schemas.absence import (
    AbsenceRequestCreate,
    AbsenceRequestRead,
    AbsenceRequestUpdate,
    AbsenceTypeRead,
)
from app.services import absence_service


router = APIRouter(prefix="/api/v1/absences", tags=["Absences"])


@router.get(
    "/types",
    response_model=list[AbsenceTypeRead],
    summary="List active absence types",
)
def list_active_absence_types(
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return absence_service.list_active_absence_types(db)


# ===================== US-01: submit absence request =====================

@router.post(
    "",
    response_model=AbsenceRequestRead,
    status_code=status.HTTP_201_CREATED,
    summary="Submit an absence request",
    responses={
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR: invalid absence type, substitute or dates"},
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED: not logged in"},
    },
)
def create_absence(
    data: AbsenceRequestCreate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return absence_service.create_absence_request(db, user.employee_id, data)


# ===================== US-02: list my absence requests =====================

@router.get(
    "",
    response_model=list[AbsenceRequestRead],
    summary="List my absence requests",
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED: not logged in"},
    },
)
def list_my_absences(
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return absence_service.list_my_absence_requests(db, user.employee_id)


# ===================== US-03: view one of my requests =====================

@router.get(
    "/{absence_request_id}",
    response_model=AbsenceRequestRead,
    summary="View one of my absence requests",
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED: not logged in"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND: request not found"},
    },
)
def get_my_absence(
    absence_request_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return absence_service.get_absence_request(
        db, user.employee_id, absence_request_id
    )


# ===================== US-04:  amend pending or approved request =====================

@router.patch(
    "/{absence_request_id}",
    response_model=AbsenceRequestRead,
    summary="Amend my pending or approved absence request",
    responses={
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR: request cannot be updated or data is invalid"},
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED: not logged in"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND: request not found"},
    },
)
def update_my_absence(
    absence_request_id: int,
    data: AbsenceRequestUpdate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return absence_service.update_absence_request(
        db, user.employee_id, absence_request_id, data
    )


# ===================== US-05: cancel pending or approved request =====================

@router.delete(
    "/{absence_request_id}",
    response_model=AbsenceRequestRead,
    summary="Cancel my pending or approved absence request",
    description="Soft cancellation: the request remains in the database with CANCELLED status.",
    responses={
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR: only pending or approved requests can be cancelled"},
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED: not logged in"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND: request not found"},
    },
)
def cancel_my_absence(
    absence_request_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return absence_service.cancel_absence_request(
        db, user.employee_id, absence_request_id
    )
