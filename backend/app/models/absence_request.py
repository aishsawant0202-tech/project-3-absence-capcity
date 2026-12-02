
from datetime import date, datetime
from enum import Enum as PyEnum

from sqlalchemy import (
    CheckConstraint,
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


class AbsenceRequestStatus(PyEnum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


class AbsenceRequest(Base):
    __tablename__ = "absence_requests"

    __table_args__ = (
        CheckConstraint(
            "end_date >= start_date",
            name="ck_absence_requests_valid_dates",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    absence_type_id: Mapped[int] = mapped_column(
        ForeignKey("absence_types.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    substitute_employee_id: Mapped[int | None] = mapped_column(
        ForeignKey("employees.id", ondelete="RESTRICT"),
        nullable=True,
    )

    start_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )

    end_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )

    employee_comment: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    status: Mapped[AbsenceRequestStatus] = mapped_column(
        Enum(AbsenceRequestStatus, name="absence_request_status"),
        nullable=False,
        default=AbsenceRequestStatus.PENDING,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
