"""Doctor's note (eAU) for a sick-leave request (Member 2, US-E11).

German law (EFZG section 5): if sick leave lasts more than 3 calendar days, a doctor's
note is needed. Since 2023 the note is electronic (eAU): HR gets it from the health
insurance, the employee uploads nothing. HR confirms here that the eAU was received.

Own table, so Member 1's absence_requests table stays unchanged.
One row per request: a note is confirmed only once.
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class MedicalCertificate(Base):
    __tablename__ = "medical_certificates"

    __table_args__ = (
        UniqueConstraint("absence_request_id", name="uq_medical_certificates_request"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    absence_request_id: Mapped[int] = mapped_column(
        ForeignKey("absence_requests.id", ondelete="RESTRICT"),
        nullable=False,
    )

    # HR Admin who confirmed it
    confirmed_by_employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="RESTRICT"),
        nullable=False,
    )

    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    confirmed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
