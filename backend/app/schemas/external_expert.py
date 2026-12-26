"""Bodies for external expert requests to Group 6 (Member 3, Sprint 3, US-S3-02)."""

from datetime import date, datetime
from decimal import Decimal
from enum import Enum

from pydantic import Field

from app.schemas.team import CamelModel


class SeniorityLevel(str, Enum):
    JUNIOR = "JUNIOR"
    SENIOR = "SENIOR"
    EXPERT = "EXPERT"


class ExternalExpertRequestCreate(CamelModel):
    """The Team Lead asks for external help for one gap.

    `fte` is the whole gap (0.5, 1.0, 1.5 ...). We split it into positions of 1.0 and one of 0.5,
    because Group 6 takes one position per request.
    """

    role_id: str = Field(min_length=1, max_length=100, description="roleId from Group 6's catalogue")
    role_name: str | None = Field(default=None, max_length=200, description="Only for display")
    seniority_level: SeniorityLevel
    start_date: date
    end_date: date
    fte: Decimal = Field(gt=0, le=5, max_digits=3, decimal_places=1, examples=[1.5],
                         description="Size of the gap: 0.5, 1.0, 1.5 ... up to 5.0")
    response_deadline: date = Field(description="Last day for suppliers to answer, before startDate")


class ExternalExpertRequestRead(CamelModel):
    """One position (one request at Group 6)."""

    id: int
    team_id: int
    gap_reference: str
    position_no: int
    source_reference: str
    role_id: str
    role_name: str | None
    seniority_level: str
    start_date: date
    end_date: date
    fte: Decimal
    volume_person_days: Decimal
    response_deadline: date
    status: str
    group6_request_id: str | None
    last_error: str | None
    rejection_reason: str | None = None
    status_checked_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class StatusRefreshResult(CamelModel):
    """Result of asking Group 6 for the current status (US-S3-03)."""
    checked: int = Field(description="Open requests we asked Group 6 about")
    changed: int = Field(description="Requests whose status changed")
    failed: int = Field(description="Requests Group 6 could not answer for")
    message: str | None = Field(default=None, description="Why some could not be checked (safe text)")
    requests: list[ExternalExpertRequestRead]