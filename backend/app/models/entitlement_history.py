"""Audit history of every entitlement change (Member 2, US-E06).

Rows are only ever added. There is no API to edit or delete them.
The same table is used by US-E04 (update) and US-E05 (carry-over).
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

# Allowed values for change_type.
CHANGE_CORRECTION = "CORRECTION"   # US-E06
CHANGE_UPDATE = "UPDATE"           # US-E04
CHANGE_CARRY_OVER = "CARRY_OVER"   # US-E05
CHANGE_EXPIRY = "EXPIRY"           # US-E05: unused carried-over days after 31 March


class EntitlementHistory(Base):
    __tablename__ = "entitlement_history"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    entitlement_id: Mapped[int] = mapped_column(
        ForeignKey("absence_entitlements.id"),
        nullable=False,
        index=True,
    )

    change_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    # Difference, for example +2.0 or -1.0.
    amount: Mapped[Decimal] = mapped_column(
        Numeric(5, 1),
        nullable=False,
    )

    # Allocated amount before and after the change.
    old_value: Mapped[Decimal] = mapped_column(
        Numeric(5, 1),
        nullable=False,
    )

    new_value: Mapped[Decimal] = mapped_column(
        Numeric(5, 1),
        nullable=False,
    )

    reason: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    changed_by_employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id"),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
