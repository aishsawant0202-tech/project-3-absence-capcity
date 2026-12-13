"""Business logic for blackout periods (Member 2, US-E07)."""

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.errors import ApiError, NOT_FOUND, VALIDATION_ERROR
from app.models import BlackoutPeriod, Team
from app.schemas.blackout_period import (
    BlackoutPeriodCreate,
    BlackoutPeriodStatusUpdate,
    BlackoutPeriodUpdate,
)

# These fields must always have a value, so an update may not set them to null.
_REQUIRED_FIELDS = {"name", "start_date", "end_date"}


def list_blackout_periods(
    db: Session,
    team_id: int | None = None,
    include_inactive: bool = False,
) -> list[BlackoutPeriod]:
    """Return blackout periods sorted by start date.

    With team_id, return the periods for that team plus the ones for all teams.
    """
    query = select(BlackoutPeriod).order_by(BlackoutPeriod.start_date)
    if not include_inactive:
        query = query.where(BlackoutPeriod.is_active.is_(True))
    if team_id is not None:
        query = query.where(
            or_(BlackoutPeriod.team_id == team_id, BlackoutPeriod.team_id.is_(None))
        )
    return list(db.scalars(query).all())


def get_blackout_period(db: Session, period_id: int) -> BlackoutPeriod:
    """Return one blackout period, or 404 if it does not exist."""
    period = db.get(BlackoutPeriod, period_id)
    if period is None:
        raise ApiError(404, NOT_FOUND, "Blackout period not found.")
    return period


def _ensure_team_exists(db: Session, team_id: int | None) -> None:
    """A team-specific blackout must point to a real team."""
    if team_id is not None and db.get(Team, team_id) is None:
        raise ApiError(404, NOT_FOUND, "Team not found.")


def _save(db: Session, period: BlackoutPeriod) -> BlackoutPeriod:
    db.commit()
    db.refresh(period)
    return period


def create_blackout_period(db: Session, data: BlackoutPeriodCreate) -> BlackoutPeriod:
    """Create a new, active blackout period."""
    _ensure_team_exists(db, data.team_id)
    period = BlackoutPeriod(**data.model_dump(), is_active=True)
    db.add(period)
    return _save(db, period)


def update_blackout_period(
    db: Session, period_id: int, data: BlackoutPeriodUpdate
) -> BlackoutPeriod:
    """Change only the fields HR Admin sent."""
    period = get_blackout_period(db, period_id)
    changes = data.model_dump(exclude_unset=True)

    for field in _REQUIRED_FIELDS:
        if field in changes and changes[field] is None:
            raise ApiError(400, VALIDATION_ERROR, f"{field} must not be empty.")

    # Check the final dates, including the ones that did not change.
    start = changes.get("start_date", period.start_date)
    end = changes.get("end_date", period.end_date)
    if end < start:
        raise ApiError(400, VALIDATION_ERROR, "End date must not be before start date.")

    if "team_id" in changes:
        _ensure_team_exists(db, changes["team_id"])

    for field, value in changes.items():
        setattr(period, field, value)
    return _save(db, period)


def set_blackout_period_status(
    db: Session, period_id: int, data: BlackoutPeriodStatusUpdate
) -> BlackoutPeriod:
    """Activate or deactivate a blackout period. Periods are never deleted."""
    period = get_blackout_period(db, period_id)
    period.is_active = data.is_active
    return _save(db, period)
