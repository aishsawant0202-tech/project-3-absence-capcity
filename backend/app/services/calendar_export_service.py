
"""Privacy-safe iCalendar export for approved team absences (US-CAP-07)."""

import hashlib
from datetime import date, datetime, timedelta, timezone

from app.dependencies import CurrentUser
from app.services.capacity_calendar_service import get_team_absence_calendar

def _format_ics_date(value: date) -> str:
    """Format a date according to the iCalendar DATE value format."""
    return value.strftime("%Y%m%d")

def generate_team_absence_ics(
    team_id: int,
    start_date: date,
    end_date: date,
    caller: CurrentUser,
    db,
) -> str:
    """Generate an iCalendar file containing privacy-safe absence events.

    Only approved absences are exported. Event titles are always 'Absent'.
    Employee names, absence types, reasons and comments are excluded.
    """

    calendar = get_team_absence_calendar(
        db=db,
        team_id=team_id,
        start_date=start_date,
        end_date=end_date,
        caller=caller,
    )

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Absence Capacity Management//Team Absences//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
    ]

    for entry in calendar["entries"]:
        # Create a stable, opaque UID without exposing employee information.
        identity = (
            f"{team_id}:{entry['employee_id']}:"
            f"{entry['start_date']}:{entry['end_date']}"
        )
        uid = hashlib.sha256(identity.encode("utf-8")).hexdigest()

        # iCalendar DATE events use an exclusive end date.
        event_start = max(entry["start_date"], start_date)
        event_end = min(entry["end_date"], end_date)
        exclusive_end = event_end + timedelta(days=1)

        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{uid}@absence-capacity.local",
            f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
            f"DTSTART;VALUE=DATE:{_format_ics_date(event_start)}",
            f"DTEND;VALUE=DATE:{_format_ics_date(exclusive_end)}",
            "SUMMARY:Absent",
            "END:VEVENT",
        ])

    lines.append("END:VCALENDAR")

    # iCalendar files use CRLF line endings.
    return "\r\n".join(lines) + "\r\n"