"""Schemas for special leave granted by HR Admin (Member 2, US-E08)."""

from datetime import date

from pydantic import Field, field_validator, model_validator

from app.schemas.team import CamelModel


class SpecialLeaveCreate(CamelModel):
    """Data HR Admin sends to grant special leave (e.g. wedding, birth, bereavement)."""

    employee_id: int = Field(gt=0)
    absence_type_id: int = Field(gt=0)
    start_date: date
    end_date: date
    reason: str = Field(min_length=1, max_length=500)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Reason must not be empty")
        return cleaned

    @model_validator(mode="after")
    def check_dates(self) -> "SpecialLeaveCreate":
        if self.end_date < self.start_date:
            raise ValueError("End date must be on or after the start date")
        return self


class SpecialLeaveRead(CamelModel):
    """The approved absence that was created for the special leave."""

    absence_request_id: int
    employee_id: int
    absence_type_id: int
    start_date: date
    end_date: date
    working_days: int
    reason: str
    status: str
