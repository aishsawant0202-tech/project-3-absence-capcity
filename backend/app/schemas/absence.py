
"""Pydantic schemas for absence request API."""

from datetime import date, datetime

from pydantic import Field, field_validator, model_validator

from app.models import AbsenceRequestStatus
from app.schemas.team import CamelModel


# ===================== Create absence request =====================

class AbsenceRequestCreate(CamelModel):
    """Request body for POST /api/v1/absences."""

    absence_type_id: int = Field(gt=0, examples=[1])
    substitute_employee_id: int | None = Field(default=None, gt=0, examples=[5])
    start_date: date = Field(examples=["2026-12-10"])
    end_date: date = Field(examples=["2026-12-12"])
    employee_comment: str | None = Field(default=None, max_length=1000)

    @field_validator("employee_comment")
    @classmethod
    def clean_comment(cls, value: str | None) -> str | None:
        if value is None:
            return None

        value = value.strip()
        return value or None

    @model_validator(mode="after")
    def validate_dates(self) -> "AbsenceRequestCreate":
        if self.end_date < self.start_date:
            raise ValueError("End date must not be before start date.")
        return self


# ===================== Read absence request =====================

class AbsenceRequestRead(CamelModel):
    """Absence request as returned by the API."""

    model_config = CamelModel.model_config | {"from_attributes": True}

    id: int
    employee_id: int
    absence_type_id: int
    substitute_employee_id: int | None
    start_date: date
    end_date: date
    employee_comment: str | None
    status: AbsenceRequestStatus
    created_at: datetime
    updated_at: datetime


# ===================== Update absence request =====================

class AbsenceRequestUpdate(CamelModel):
    """Request body for PATCH /api/v1/absences/{id}."""

    model_config = CamelModel.model_config | {"extra": "forbid"}

    absence_type_id: int | None = Field(default=None, gt=0)
    substitute_employee_id: int | None = Field(default=None, gt=0)
    start_date: date | None = None
    end_date: date | None = None
    employee_comment: str | None = Field(default=None, max_length=1000)

    @field_validator("absence_type_id", "start_date", "end_date")
    @classmethod
    def required_fields_not_null(cls, value):
        if value is None:
            raise ValueError("This field must not be null.")
        return value

    @field_validator("employee_comment")
    @classmethod
    def clean_comment(cls, value: str | None) -> str | None:
        if value is None:
            return None

        value = value.strip()
        return value or None

    @model_validator(mode="after")
    def validate_dates(self) -> "AbsenceRequestUpdate":
        if self.start_date is not None and self.end_date is not None:
            if self.end_date < self.start_date:
                raise ValueError("End date must not be before start date.")
        return self


class AbsenceTypeRead(CamelModel):
    """Active absence type returned by the API."""

    model_config = CamelModel.model_config | {"from_attributes": True}

    id: int
    code: str
    name: str
    description: str | None
    requires_substitute: bool
    deducts_entitlement: bool