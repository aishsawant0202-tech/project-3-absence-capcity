from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AbsenceType(Base):
    __tablename__ = "absence_types"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    code: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    requires_substitute: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    deducts_entitlement: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )

    # NEW (US-E01): does this absence type reduce team capacity?
    affects_capacity: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )

    # NEW (US-E11): sick leave needs a doctor's note (eAU) when it lasts MORE than this many
    # calendar days. German law (EFZG section 5): 3. Empty = no note needed. 0 = from day 1.
    medical_certificate_after_days: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    # NEW (US-E08): requests of this type are approved by HR Admin, not by the Team Lead (e.g. special leave).
    hr_only: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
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