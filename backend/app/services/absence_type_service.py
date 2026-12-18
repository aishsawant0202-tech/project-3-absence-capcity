"""Business logic for HR Admin management of absence types (US-E01)."""

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import ApiError, NOT_FOUND, VALIDATION_ERROR
from app.models import AbsenceType
from app.schemas.absence_type import (
    AbsenceTypeCreate,
    AbsenceTypeStatusUpdate,
    AbsenceTypeUpdate,
)

ABSENCE_TYPE_CODE_TAKEN = "ABSENCE_TYPE_CODE_TAKEN"

# These fields must always have a value, so an update may not set them to null.
_REQUIRED_FIELDS = {
    "code",
    "name",
    "requires_substitute",
    "deducts_entitlement",
    "affects_capacity",
    "hr_only",
}


def list_absence_types(db: Session, include_inactive: bool = False) -> list[AbsenceType]:
    """Return absence types sorted by name. Inactive ones only if asked."""
    query = select(AbsenceType).order_by(AbsenceType.name)
    if not include_inactive:
        query = query.where(AbsenceType.is_active.is_(True))
    return list(db.scalars(query).all())


def get_absence_type(db: Session, absence_type_id: int) -> AbsenceType:
    """Return one absence type, or 404 if it does not exist."""
    absence_type = db.get(AbsenceType, absence_type_id)
    if absence_type is None:
        raise ApiError(404, NOT_FOUND, "Absence type not found.")
    return absence_type


def _ensure_code_is_free(db: Session, code: str, exclude_id: int | None = None) -> None:
    """Stop with 409 if another absence type already uses this code."""
    query = select(AbsenceType.id).where(func.upper(AbsenceType.code) == code.upper())
    if exclude_id is not None:
        query = query.where(AbsenceType.id != exclude_id)
    if db.scalar(query) is not None:
        raise ApiError(
            409,
            ABSENCE_TYPE_CODE_TAKEN,
            f"An absence type with code '{code}' already exists.",
        )


def _save(db: Session, absence_type: AbsenceType) -> AbsenceType:
    """Commit the change. If the database still finds a duplicate, return 409."""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(
            409,
            ABSENCE_TYPE_CODE_TAKEN,
            "An absence type with this code already exists.",
        ) from None
    db.refresh(absence_type)
    return absence_type


def create_absence_type(db: Session, data: AbsenceTypeCreate) -> AbsenceType:
    """Create a new, active absence type."""
    _ensure_code_is_free(db, data.code)
    absence_type = AbsenceType(**data.model_dump(), is_active=True)
    db.add(absence_type)
    return _save(db, absence_type)


def update_absence_type(
    db: Session, absence_type_id: int, data: AbsenceTypeUpdate
) -> AbsenceType:
    """Change only the fields HR Admin sent."""
    absence_type = get_absence_type(db, absence_type_id)
    changes = data.model_dump(exclude_unset=True)

    for field in _REQUIRED_FIELDS:
        if field in changes and changes[field] is None:
            raise ApiError(400, VALIDATION_ERROR, f"{field} must not be empty.")

    if "code" in changes:
        _ensure_code_is_free(db, changes["code"], exclude_id=absence_type.id)

    for field, value in changes.items():
        setattr(absence_type, field, value)
    return _save(db, absence_type)


def set_absence_type_status(
    db: Session, absence_type_id: int, data: AbsenceTypeStatusUpdate
) -> AbsenceType:
    """Activate or deactivate an absence type. Types are never deleted."""
    absence_type = get_absence_type(db, absence_type_id)
    absence_type.is_active = data.is_active
    return _save(db, absence_type)