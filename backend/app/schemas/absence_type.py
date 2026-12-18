"""Schemas for HR Admin management of absence types (US-E01)."""

from datetime import datetime

from pydantic import Field, field_validator

from app.schemas.team import CamelModel


def _clean_code(value: str) -> str:
    """Make codes consistent: ' sick leave ' -> 'SICK_LEAVE'."""
    cleaned = value.strip().upper().replace(" ", "_")
    if not cleaned:
        raise ValueError("Code must not be empty")
    return cleaned


def _clean_name(value: str) -> str:
    """Remove extra spaces and reject empty names."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Name must not be empty")
    return cleaned


class AbsenceTypeCreate(CamelModel):
    """Data HR Admin sends to create a new absence type."""

    code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=100)
    description: str | None = None
    requires_substitute: bool = False
    deducts_entitlement: bool = True
    affects_capacity: bool = True
    # Doctor's note (eAU) needed when the absence is longer than this many calendar days. Empty = never.
    medical_certificate_after_days: int | None = Field(default=None, ge=0, le=365)
    # Requests of this type are approved by HR Admin instead of the Team Lead (e.g. special leave).
    hr_only: bool = False

    @field_validator("code")
    @classmethod
    def clean_code(cls, value: str) -> str:
        return _clean_code(value)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return _clean_name(value)


class AbsenceTypeUpdate(CamelModel):
    """Data HR Admin sends to edit a type. Only the sent fields change."""

    code: str | None = Field(default=None, min_length=1, max_length=50)
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = None
    requires_substitute: bool | None = None
    deducts_entitlement: bool | None = None
    affects_capacity: bool | None = None
    medical_certificate_after_days: int | None = Field(default=None, ge=0, le=365)
    hr_only: bool | None = None

    @field_validator("code")
    @classmethod
    def clean_code(cls, value: str | None) -> str | None:
        return None if value is None else _clean_code(value)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        return None if value is None else _clean_name(value)


class AbsenceTypeStatusUpdate(CamelModel):
    """Data HR Admin sends to activate or deactivate a type."""

    is_active: bool


class AbsenceTypeAdminRead(CamelModel):
    """Full absence type returned to HR Admin, including all rules."""

    model_config = CamelModel.model_config | {"from_attributes": True}

    id: int
    code: str
    name: str
    description: str | None
    requires_substitute: bool
    deducts_entitlement: bool
    affects_capacity: bool
    medical_certificate_after_days: int | None
    hr_only: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime