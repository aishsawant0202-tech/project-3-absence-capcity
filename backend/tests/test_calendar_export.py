
from datetime import date

from app.models import AbsenceRequestStatus, AbsenceType
from tests.conftest import headers
from tests.test_capacity_calendar import (
    add_absence,
    create_calendar_team,
)


URL = "/api/v1/teams"


def create_approved_absence(db, employee_id):
    absence_type = AbsenceType(
        code="EXPORT_TEST",
        name="Private Vacation Type",
        affects_capacity=True,
    )
    db.add(absence_type)
    db.commit()
    db.refresh(absence_type)

    add_absence(
        db,
        employee_id,
        AbsenceRequestStatus.APPROVED,
        date(2026, 12, 10),
        date(2026, 12, 12),
        absence_type,
    )


def test_export_returns_ics_file(client, db, make_employee):
    team, lead = create_calendar_team(client, make_employee)
    member = make_employee(team_id=team["id"])
    create_approved_absence(db, member.id)

    response = client.get(
        f"{URL}/{team['id']}/absences/export",
        params={
            "start_date": "2026-12-01",
            "end_date": "2026-12-31",
        },
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 200
    assert "text/calendar" in response.headers["content-type"]
    assert 'attachment; filename="team_' in response.headers[
        "content-disposition"
    ]
    assert response.text.startswith("BEGIN:VCALENDAR")
    assert response.text.endswith("END:VCALENDAR\r\n")


def test_export_contains_only_privacy_safe_event_data(
    client, db, make_employee
):
    team, lead = create_calendar_team(client, make_employee)
    member = make_employee(team_id=team["id"])
    create_approved_absence(db, member.id)

    response = client.get(
        f"{URL}/{team['id']}/absences/export",
        params={
            "start_date": "2026-12-01",
            "end_date": "2026-12-31",
        },
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 200
    assert "SUMMARY:Absent" in response.text
    assert "DTSTART;VALUE=DATE:20261210" in response.text
    assert "DTEND;VALUE=DATE:20261213" in response.text

    assert "First2 Last2" not in response.text
    assert "Private Vacation Type" not in response.text
    assert "Private employee comment" not in response.text
    assert "employee_comment" not in response.text


def test_pending_absence_is_not_exported(
    client, db, make_employee
):
    team, lead = create_calendar_team(client, make_employee)
    member = make_employee(team_id=team["id"])

    absence_type = AbsenceType(
        code="PENDING_EXPORT",
        name="Pending Leave",
        affects_capacity=True,
    )
    db.add(absence_type)
    db.commit()
    db.refresh(absence_type)

    add_absence(
        db,
        member.id,
        AbsenceRequestStatus.PENDING,
        date(2026, 12, 10),
        date(2026, 12, 12),
        absence_type,
    )

    response = client.get(
        f"{URL}/{team['id']}/absences/export",
        params={
            "start_date": "2026-12-01",
            "end_date": "2026-12-31",
        },
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 200
    assert "BEGIN:VEVENT" not in response.text
    assert "SUMMARY:Absent" not in response.text


def test_export_clips_event_to_requested_date_range(
    client, db, make_employee
):
    team, lead = create_calendar_team(client, make_employee)
    member = make_employee(team_id=team["id"])
    create_approved_absence(db, member.id)

    response = client.get(
        f"{URL}/{team['id']}/absences/export",
        params={
            "start_date": "2026-12-11",
            "end_date": "2026-12-11",
        },
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 200
    assert "DTSTART;VALUE=DATE:20261211" in response.text
    assert "DTEND;VALUE=DATE:20261212" in response.text


def test_non_member_cannot_export_team_absences(
    client, make_employee
):
    team, _ = create_calendar_team(client, make_employee)
    outsider = make_employee()

    response = client.get(
        f"{URL}/{team['id']}/absences/export",
        params={
            "start_date": "2026-12-01",
            "end_date": "2026-12-31",
        },
        headers=headers("EMPLOYEE", outsider.id),
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_invalid_date_range_is_rejected(
    client, make_employee
):
    team, lead = create_calendar_team(client, make_employee)

    response = client.get(
        f"{URL}/{team['id']}/absences/export",
        params={
            "start_date": "2026-12-31",
            "end_date": "2026-12-01",
        },
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
