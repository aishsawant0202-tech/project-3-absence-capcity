"""Leave entitlement per employee, absence type and leave period (Member 2, US-E02)."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AbsenceEntitlement(Base):
    __tablename__ = "absence_entitlements"
    __table_args__ = (
        UniqueConstraint(
            "employee_id",
            "absence_type_id",
            "leave_period",
            name="uq_entitlement_employee_type_period",
        ),
        CheckConstraint("allocated_amount >= 0", name="ck_entitlement_allocated_not_negative"),
        CheckConstraint("carried_over_amount >= 0", name="ck_entitlement_carried_not_negative"),
        CheckConstraint("used_amount >= 0", name="ck_entitlement_used_not_negative"),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id"),
        nullable=False,
        index=True,
    )

    absence_type_id: Mapped[int] = mapped_column(
        ForeignKey("absence_types.id"),
        nullable=False,
    )

    # The leave year, for example 2026.
    leave_period: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    # Days given by HR Admin. One decimal place allows half days (e.g. 2.5).
    allocated_amount: Mapped[Decimal] = mapped_column(
        Numeric(5, 1),
        nullable=False,
    )

    # Days brought over from the previous period (US-E05).
    carried_over_amount: Mapped[Decimal] = mapped_column(
        Numeric(5, 1),
        nullable=False,
        default=Decimal("0"),
        server_default=text("0"),
    )

    # Days already taken by approved absences.
    used_amount: Mapped[Decimal] = mapped_column(
        Numeric(5, 1),
        nullable=False,
        default=Decimal("0"),
        server_default=text("0"),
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