from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class NewEmployeeRegisteredEvent(BaseModel):
    """Group 2's event (their openapi.yaml v0.1.0). Unknown fields are ignored."""

    eventId: UUID
    eventType: Literal["NewEmployeeRegistered"]
    version: int | None = None
    employeeId: UUID
    department: str | None = Field(default=None, max_length=200)
    startDate: date
    endDate: date | None = None  # only for external experts
    vacationDaysPerYear: int | None = Field(default=None, ge=0, le=366)


class EventReceipt(BaseModel):
    eventId: UUID
    duplicate: bool
