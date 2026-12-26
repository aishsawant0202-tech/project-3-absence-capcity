"""External expert request sent to Group 6 (Member 3, Sprint 3, US-S3-02).

PURPOSE
When a team has a capacity gap, its Team Lead asks Group 6 (External Recruiting) for an
external expert. One row = one position, as Group 6 wants it (fte is 1.0 or 0.5).
A gap of 1.5 FTE becomes two rows with the same gap_reference (positions 1 and 2).

We keep Group 6's requestId, so later status updates (US-S3-03) and the event
ExternalExpertSelected (US-S3-01) can be matched to our row and to our fte.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

# Our own status before Group 6 has the request. After that, status is Group 6's status
# (DRAFT, APPROVED, REJECTED, SENT, ORDERED, CANCELLED).
STATUS_NOT_SENT = "NOT_SENT"        # saved here, Group 6 call not done or failed (can be retried)
# Group 6 statuses that can still change: only these are asked again (US-S3-03)
OPEN_STATUSES = ("DRAFT", "APPROVED", "SENT")

class ExternalExpertRequest(Base):
    __tablename__ = "external_expert_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    team_id: Mapped[int] = mapped_column(
        ForeignKey("teams.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    created_by_employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False
    )

    # Our ID for the gap, shared by all positions of one gap, e.g. "g3-gap-7f3a9c1d"
    gap_reference: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    position_no: Mapped[int] = mapped_column(Integer, nullable=False)
    # What Group 6 calls sourceReference: gap_reference + "-" + position_no (unique)
    source_reference: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)

    role_id: Mapped[str] = mapped_column(String(100), nullable=False)       # from Group 6's catalogue
    role_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    seniority_level: Mapped[str] = mapped_column(String(10), nullable=False)  # JUNIOR, SENIOR, EXPERT
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    fte: Mapped[Decimal] = mapped_column(Numeric(3, 2), nullable=False)       # 1.00 or 0.50
    volume_person_days: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    response_deadline: Mapped[date] = mapped_column(Date, nullable=False)

    status: Mapped[str] = mapped_column(String(20), nullable=False, default=STATUS_NOT_SENT)
    group6_request_id: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)
    # Short reason why the call to Group 6 failed (no secrets, no answer bodies)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    # US-S3-03: Group 6's reason when it rejected the request, and when we last asked Group 6
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    status_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
