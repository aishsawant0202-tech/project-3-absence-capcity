"""Schemas for blackout periods (Member 2, US-E07)."""

from datetime import date, datetime

from pydantic import Field, field_validator, model_validator

from app.schemas.team import CamelModel


def _clean_name(value: str) -> str:
    """Remove extra spaces and reject empty names."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Name must not be empty")
    return cleaned


class BlackoutPeriodCreate(CamelModel):
    """Data HR Admin sends to create a blackout period."""

    name: str = Field(min_length=1, max_length=100)
    start_date: date
    end_date: date
    team_id: int | None = Field(default=None, gt=0)  # empty = all teams
    description: str | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return _clean_name(value)

    @model_validator(mode="after")
    def check_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("End date must not be before start date")
        return self


class BlackoutPeriodUpdate(CamelModel):
    """Data HR Admin sends to edit a blackout period. Only sent fields change."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    start_date: date | None = None
    end_date: date | None = None
    team_id: int | None = Field(default=None, gt=0)
    description: str | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        return None if value is None else _clean_name(value)


class BlackoutPeriodStatusUpdate(CamelModel):
    """Data HR Admin sends to activate or deactivate a blackout period."""

    is_active: bool


class BlackoutPeriodRead(CamelModel):
    """Blackout period returned by the API."""

    model_config = CamelModel.model_config | {"from_attributes": True}

    id: int
    name: str
    start_date: date
    end_date: date
    team_id: int | None
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
