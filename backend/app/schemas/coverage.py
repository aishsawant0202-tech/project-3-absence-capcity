
"""Pydantic schemas for coverage plan API (US-CAP-06)."""

from datetime import date, datetime

from pydantic import Field, model_validator

from app.models import CoveragePlanStatus
from app.schemas.team import CamelModel


class CoveragePlanCreate(CamelModel):
    """Request body for POST /api/v1/coverage-plans."""

    team_id: int = Field(gt=0, examples=[1])
    absence_id: int = Field(gt=0, examples=[101])
    substitute_employee_id: int = Field(gt=0, examples=[5])
    start_date: date = Field(examples=["2026-12-10"])
    end_date: date = Field(examples=["2026-12-12"])
    notes: str | None = Field(
        default=None,
        max_length=1000,
        examples=["Substitute will handle the assigned tasks."],
    )

    @model_validator(mode="after")
    def validate_dates(self) -> "CoveragePlanCreate":
        if self.end_date < self.start_date:
            raise ValueError("End date must not be before start date.")
        return self

    @model_validator(mode="after")
    def clean_notes(self) -> "CoveragePlanCreate":
        if self.notes is not None:
            self.notes = self.notes.strip() or None
        return self


class CoveragePlanRead(CamelModel):
    """Coverage plan returned by the API."""

    model_config = CamelModel.model_config | {"from_attributes": True}

    id: int
    team_id: int
    absence_id: int
    substitute_employee_id: int
    start_date: date
    end_date: date
    status: CoveragePlanStatus
    notes: str | None
    created_at: datetime
