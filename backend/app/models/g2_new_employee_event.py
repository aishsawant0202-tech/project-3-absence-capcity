from datetime import date, datetime

from sqlalchemy import Date, DateTime, Integer, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class G2NewEmployeeEvent(Base):
    """NewEmployeeRegistered events received from Group 2 (Onboarding).

    Only stored for now: G2 sends no name, email, team or working-time share,
    so an Employee cannot be created from the event yet.
    """

    __tablename__ = "g2_new_employee_events"

    event_id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True)
    employee_ref: Mapped[str] = mapped_column(Uuid(as_uuid=False), nullable=False, index=True)
    version: Mapped[int | None] = mapped_column(Integer)
    department: Mapped[str | None] = mapped_column(String(200))
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date)
    vacation_days_per_year: Mapped[int | None] = mapped_column(Integer)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
