
"""Coverage plan model for US-CAP-06."""

from datetime import date, datetime
from enum import Enum as PyEnum

from sqlalchemy import (
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class CoveragePlanStatus(PyEnum):
    PLANNED = "PLANNED"


class CoveragePlan(Base):
    __tablename__ = "coverage_plans"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    team_id: Mapped[int] = mapped_column(
        ForeignKey("teams.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    absence_id: Mapped[int] = mapped_column(
    ForeignKey("absence_requests.id", ondelete="RESTRICT"),
    nullable=False,
    index=True,
    )

    substitute_employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)

    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    status: Mapped[CoveragePlanStatus] = mapped_column(
        Enum(CoveragePlanStatus, name="coverage_plan_status"),
        nullable=False,
        default=CoveragePlanStatus.PLANNED,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
