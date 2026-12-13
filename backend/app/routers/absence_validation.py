"""Absence validation and public holiday API (Member 2, US-E09)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, get_current_user
from app.errors import ApiError
from app.models import SystemRole
from app.schemas.absence_validation import (
    AbsenceValidationRequest,
    AbsenceValidationResult,
    PublicHolidayRead,
)
from app.services import absence_validation_service
from app.services.public_holidays import hesse_public_holidays


router = APIRouter(prefix="/api/v1", tags=["Absence Validation"])


@router.post(
    "/absence-validation",
    response_model=AbsenceValidationResult,
    summary="Check an absence before submitting it (HR Admin, or the employee themself)",
    description="Checks dates, blackout periods and remaining entitlement. "
                "Weekends and Hesse public holidays are not counted.",
)
def validate_absence(
    data: AbsenceValidationRequest,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    if user.role != SystemRole.HR_ADMIN and user.employee_id != data.employee_id:
        raise ApiError(403, "FORBIDDEN", "You can only check your own absences.")
    return absence_validation_service.validate_absence(
        db, data.employee_id, data.absence_type_id, data.start_date, data.end_date
    )


@router.get(
    "/public-holidays",
    response_model=list[PublicHolidayRead],
    summary="Hesse public holidays for one year (any logged-in user)",
)
def list_public_holidays(
    year: int = Query(ge=2000, le=2100),
    user: CurrentUser = Depends(get_current_user),
):
    return [
        {"date": day, "name": name}
        for day, name in hesse_public_holidays(year).items()
    ]
