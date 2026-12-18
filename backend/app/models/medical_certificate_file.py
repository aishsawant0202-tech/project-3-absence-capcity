"""Uploaded doctor's note (file) for a sick-leave request (Member 2, US-E11).

Most employees in Germany do not upload anything: the doctor sends the eAU to the health
insurance. Privately insured employees still get a paper note, so they upload it here.

Health data (GDPR art. 9): only the employee and HR Admin can download the file.
The Team Lead only sees the status (uploaded / confirmed), never the file.
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, LargeBinary, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class MedicalCertificateFile(Base):
    __tablename__ = "medical_certificate_files"

    __table_args__ = (
        UniqueConstraint("absence_request_id", name="uq_medical_certificate_files_request"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    absence_request_id: Mapped[int] = mapped_column(
        ForeignKey("absence_requests.id", ondelete="RESTRICT"),
        nullable=False,
    )

    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)

    uploaded_by_employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="RESTRICT"),
        nullable=False,
    )

    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
