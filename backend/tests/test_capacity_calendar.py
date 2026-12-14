
from datetime import date

from app.models import (
    AbsenceRequest,
    AbsenceRequestStatus,
    AbsenceType,
)
from tests.conftest import headers


URL = "/api/v1/teams"


def create_calendar_team(client, make_employee):
    lead = make_employee()

    response = client.post(
        URL,
        json={
            "name": "Calendar Test Team",
            "minRequiredFte": 2.0,
        },
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 201
    return response.json(), lead


def add_absence(db, employee_id, status, start, end, absence_type):
    absence = AbsenceRequest(
        employee_id=employee_id,
        absence_type_id=absence_type.id,
        start_date=start,
        end_date=end,
        status=status,
        employee_comment="Private employee comment",
    )
    db.add(absence)
    db.commit()
    return absence


def test_team_lead_sees_approved_absence_and_type(
    client, db, make_employee
):
    team, lead = create_calendar_team(client, make_employee)
    member = make_employee(team_id=team["id"])

    absence_type = AbsenceType(
        code="VACATION",
        name="Vacation",
        affects_capacity=True,
    )
    db.add(absence_type)
    db.commit()
    db.refresh(absence_type)

    add_absence(
        db, member.id, AbsenceRequestStatus.APPROVED,
        date(2026, 12, 10), date(2026, 12, 12), absence_type
    )

    response = client.get(
        f"{URL}/{team['id']}/absences",
        params={
            "start_date": "2026-12-01",
            "end_date": "2026-12-31",
        },
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 200
    entry = response.json()["entries"][0]

    assert entry["employeeId"] == member.id
    assert entry["displayName"] == "First2 Last2"
    assert entry["availability"] == "ABSENT"
    assert entry["absenceType"] == "Vacation"
    assert "employeeComment" not in entry


def test_ordinary_member_does_not_see_absence_type(
    client, db, make_employee
):
    team, lead = create_calendar_team(client, make_employee)
    member = make_employee(team_id=team["id"])

    absence_type = AbsenceType(
        code="SICK",
        name="Sick Leave",
        affects_capacity=True,
    )
    db.add(absence_type)
    db.commit()
    db.refresh(absence_type)

    add_absence(
        db, member.id, AbsenceRequestStatus.APPROVED,
        date(2026, 12, 10), date(2026, 12, 12), absence_type
    )

    response = client.get(
        f"{URL}/{team['id']}/absences",
        params={
            "start_date": "2026-12-01",
            "end_date": "2026-12-31",
        },
       headers=headers("EMPLOYEE", member.id),
    )

    assert response.status_code == 200
    entry = response.json()["entries"][0]

    assert entry["availability"] == "ABSENT"
    assert "absenceType" not in entry
    assert "employeeComment" not in entry


def test_hr_admin_can_view_absence_type(
    client, db, make_employee
):
    team, lead = create_calendar_team(client, make_employee)

    absence_type = AbsenceType(
        code="SPECIAL",
        name="Special Leave",
        affects_capacity=True,
    )
    db.add(absence_type)
    db.commit()
    db.refresh(absence_type)

    add_absence(
        db, lead.id, AbsenceRequestStatus.APPROVED,
        date(2026, 12, 10), date(2026, 12, 12), absence_type
    )

    response = client.get(
        f"{URL}/{team['id']}/absences",
        params={
            "start_date": "2026-12-01",
            "end_date": "2026-12-31",
        },
        headers=headers("HR_ADMIN", 999),
    )

    assert response.status_code == 200
    assert response.json()["entries"][0]["absenceType"] == "Special Leave"


def test_pending_absence_is_not_displayed(
    client, db, make_employee
):
    team, lead = create_calendar_team(client, make_employee)
    member = make_employee(team_id=team["id"])

    absence_type = AbsenceType(
        code="VACATION",
        name="Vacation",
        affects_capacity=True,
    )
    db.add(absence_type)
    db.commit()
    db.refresh(absence_type)

    add_absence(
        db, member.id, AbsenceRequestStatus.PENDING,
        date(2026, 12, 10), date(2026, 12, 12), absence_type
    )

    response = client.get(
        f"{URL}/{team['id']}/absences",
        params={
            "start_date": "2026-12-01",
            "end_date": "2026-12-31",
        },
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 200
    assert response.json()["entries"] == []


def test_absence_overlapping_calendar_period_is_included(
    client, db, make_employee
):
    team, lead = create_calendar_team(client, make_employee)
    member = make_employee(team_id=team["id"])

    absence_type = AbsenceType(
        code="VACATION",
        name="Vacation",
        affects_capacity=True,
    )
    db.add(absence_type)
    db.commit()
    db.refresh(absence_type)

    add_absence(
        db, member.id, AbsenceRequestStatus.APPROVED,
        date(2026, 11, 28), date(2026, 12, 3), absence_type
    )

    response = client.get(
        f"{URL}/{team['id']}/absences",
        params={
            "start_date": "2026-12-01",
            "end_date": "2026-12-31",
        },
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 200
    assert len(response.json()["entries"]) == 1


def test_non_member_cannot_view_team_calendar(
    client, make_employee
):
    team, _ = create_calendar_team(client, make_employee)
    outsider = make_employee()

    response = client.get(
        f"{URL}/{team['id']}/absences",
        params={
            "start_date": "2026-12-01",
            "end_date": "2026-12-31",
        },
        headers=headers("EMPLOYEE", outsider.id),
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_unknown_team_returns_404(client):
    response = client.get(
        f"{URL}/999/absences",
        params={
            "start_date": "2026-12-01",
            "end_date": "2026-12-31",
        },
        headers=headers("HR_ADMIN", 999),
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_invalid_date_range_returns_400(
    client, make_employee
):
    team, lead = create_calendar_team(client, make_employee)

    response = client.get(
        f"{URL}/{team['id']}/absences",
        params={
            "start_date": "2026-12-31",
            "end_date": "2026-12-01",
        },
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
