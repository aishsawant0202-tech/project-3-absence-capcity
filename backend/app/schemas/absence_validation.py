"""Schemas for absence validation and public holidays (Member 2, US-E09)."""

from datetime import date

from pydantic import Field, model_validator

from app.schemas.team import CamelModel


class AbsenceValidationRequest(CamelModel):
    """The absence a user wants to check before submitting it."""

    employee_id: int = Field(gt=0)
    absence_type_id: int = Field(gt=0)
    start_date: date
    end_date: date

    @model_validator(mode="after")
    def check_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("End date must not be before start date")
        return self


class PeriodBalance(CamelModel):
    """How the absence affects one leave period (year)."""

    leave_period: int
    working_days: int
    remaining_before: float
    remaining_after: float


class AbsenceValidationResult(CamelModel):
    """Returned when the absence is valid."""

    valid: bool = True
    working_days: int
    deducts_entitlement: bool
    periods: list[PeriodBalance]


class PublicHolidayRead(CamelModel):
    """One public holiday."""

    date: date
    name: str
