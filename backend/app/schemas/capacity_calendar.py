
"""Response schemas for the team absence calendar."""

from datetime import date

from app.schemas.team import CamelModel


class TeamAbsenceCalendarEntry(CamelModel):
    """One absence displayed in the team calendar."""

    employee_id: int
    display_name: str
    start_date: date
    end_date: date
    availability: str = "ABSENT"

    # Visible only to the team lead and HR administrator.
    absence_type: str | None = None


class TeamAbsenceCalendarRead(CamelModel):
    """Team absence calendar response."""

    team_id: int
    entries: list[TeamAbsenceCalendarEntry]
