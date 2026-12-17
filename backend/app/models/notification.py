"""In-app notification for an employee (Member 3, AP-05).

Privacy: only the status and the dates of the request are stored. Never the absence type,
the employee's comment or the rejection reason.
"""

from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

ABSENCE_APPROVED = "ABSENCE_APPROVED"
ABSENCE_REJECTED = "ABSENCE_REJECTED"


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), nullable=False, index=True)
    notification_type: Mapped[str] = mapped_column(String(30), nullable=False)
    absence_request_id: Mapped[int | None] = mapped_column(ForeignKey("absence_requests.id"), nullable=True)
    message: Mapped[str] = mapped_column(String(255), nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
