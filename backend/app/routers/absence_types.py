"""Absence type management API for HR Admin (Member 2, US-E01)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, get_current_user, require_role
from app.models import SystemRole
from app.schemas.absence_type import (
    AbsenceTypeAdminRead,
    AbsenceTypeCreate,
    AbsenceTypeStatusUpdate,
    AbsenceTypeUpdate,
)
from app.services import absence_type_service


router = APIRouter(prefix="/api/v1/absence-types", tags=["Absence Types"])


# ---------- Read (any logged-in user) ----------

@router.get(
    "",
    response_model=list[AbsenceTypeAdminRead],
    summary="List active absence types (any logged-in user)",
)
def list_active_absence_types(
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return absence_type_service.list_absence_types(db, include_inactive=False)


@router.get(
    "/all",
    response_model=list[AbsenceTypeAdminRead],
    summary="List all absence types, including inactive (HR Admin only)",
)
def list_all_absence_types(
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(SystemRole.HR_ADMIN)),
):
    return absence_type_service.list_absence_types(db, include_inactive=True)


@router.get(
    "/{absence_type_id}",
    response_model=AbsenceTypeAdminRead,
    summary="Get one absence type (any logged-in user)",
)
def get_absence_type(
    absence_type_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return absence_type_service.get_absence_type(db, absence_type_id)


# ---------- Change (HR Admin only) ----------

@router.post(
    "",
    response_model=AbsenceTypeAdminRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create an absence type (HR Admin only)",
)
def create_absence_type(
    data: AbsenceTypeCreate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(SystemRole.HR_ADMIN)),
):
    return absence_type_service.create_absence_type(db, data)


@router.put(
    "/{absence_type_id}",
    response_model=AbsenceTypeAdminRead,
    summary="Edit an absence type and its rules (HR Admin only)",
)
def update_absence_type(
    absence_type_id: int,
    data: AbsenceTypeUpdate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(SystemRole.HR_ADMIN)),
):
    return absence_type_service.update_absence_type(db, absence_type_id, data)


@router.patch(
    "/{absence_type_id}/status",
    response_model=AbsenceTypeAdminRead,
    summary="Activate or deactivate an absence type (HR Admin only)",
)
def set_absence_type_status(
    absence_type_id: int,
    data: AbsenceTypeStatusUpdate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(SystemRole.HR_ADMIN)),
):
    return absence_type_service.set_absence_type_status(db, absence_type_id, data)