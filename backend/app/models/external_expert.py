"""External experts that Group 6 has selected for our teams (Member 3, Sprint 3, US-S3-01).

PURPOSE
Group 6 publishes events when an external expert is selected, changed (extended) or
cancelled. We read them with GET /api/events?after_id=... and keep:

- ExternalExpert: one row per Group 6 order (= one expert for one of our requests).
  Its fte comes from OUR request (1.0 or 0.5), because the event has no fte.
  ACTIVE and ENDED_EARLY experts are added to the team capacity (start..end date).
- Group6Event: every event we have read, so the same event is never applied twice
  (idempotencyKey), and so we know where to continue next time (highest feed id).
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Integer, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

EXPERT_ACTIVE = "ACTIVE"            # selected or extended: counted in the capacity
EXPERT_ENDED_EARLY = "ENDED_EARLY"  # cancelled with a last day: counted until the new end date
EXPERT_CANCELLED = "CANCELLED"      # cancelled: not counted
COUNTED_STATUSES = (EXPERT_ACTIVE, EXPERT_ENDED_EARLY)

EVENT_APPLIED = "APPLIED"   # changed our data
EVENT_IGNORED = "IGNORED"   # not for one of our requests, or a type we do not use


class ExternalExpert(Base):
    __tablename__ = "external_experts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    team_id: Mapped[int] = mapped_column(
        ForeignKey("teams.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    request_id: Mapped[int] = mapped_column(
        ForeignKey("external_expert_requests.id", ondelete="RESTRICT"), nullable=False
    )
    group6_request_id: Mapped[str] = mapped_column(String(64), nullable=False)
    order_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expert_id: Mapped[str | None] = mapped_column(String(100), nullable=True)  # pseudonym, no name
    role_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    role_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    seniority_level: Mapped[str | None] = mapped_column(String(10), nullable=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    fte: Mapped[Decimal] = mapped_column(Numeric(3, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=EXPERT_ACTIVE)
    last_event_type: Mapped[str] = mapped_column(String(60), nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class Group6Event(Base):
    __tablename__ = "group6_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    feed_id: Mapped[int | None] = mapped_column(Integer, nullable=True, unique=True)  # Group 6's `id`
    event_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(200), nullable=True, unique=True)
    group6_request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    result: Mapped[str] = mapped_column(String(20), nullable=False)
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )