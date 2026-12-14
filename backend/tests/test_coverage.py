
"""Tests for coverage plan management (US-CAP-06)."""

from datetime import date

from app.models import (
    AbsenceRequest,
    AbsenceRequestStatus,
    AbsenceType,
    EmployeeStatus,
)
from tests.conftest import headers


TEAMS_URL = "/api/v1/teams"
COVERAGE_URL = "/api/v1/coverage-plans"

START = date(2026, 12, 10)
END = date(2026, 12, 12)


def create_team(client, make_employee, name="Coverage Test Team"):
    lead = make_employee()

    response = client.post(
        TEAMS_URL,
        json={
            "name": name,
            "minRequiredFte": 2.0,
        },
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 201
    return response.json(), lead


def create_absence_type(db):
    absence_type = AbsenceType(
        code="VACATION",
        name="Vacation",
        affects_capacity=True,
    )
    db.add(absence_type)
    db.commit()
    db.refresh(absence_type)
    return absence_type


def create_absence(db, employee_id, absence_type, status=AbsenceRequestStatus.APPROVED):
    absence = AbsenceRequest(
        employee_id=employee_id,
        absence_type_id=absence_type.id,
        start_date=START,
        end_date=END,
        status=status,
        employee_comment="Test absence",
    )
    db.add(absence)
    db.commit()
    db.refresh(absence)
    return absence


def coverage_payload(team_id, absence_id, substitute_id):
    return {
        "teamId": team_id,
        "absenceId": absence_id,
        "substituteEmployeeId": substitute_id,
        "startDate": START.isoformat(),
        "endDate": END.isoformat(),
        "notes": "Substitute will handle the assigned tasks.",
    }


def create_valid_setup(client, db, make_employee):
    team, lead = create_team(client, make_employee)
    absent_employee = make_employee(team_id=team["id"])
    substitute = make_employee(team_id=team["id"])

    absence_type = create_absence_type(db)
    absence = create_absence(db, absent_employee.id, absence_type)

    return team, lead, absence, substitute


def test_team_lead_can_create_coverage_plan(client, db, make_employee):
    team, lead, absence, substitute = create_valid_setup(
        client, db, make_employee
    )

    response = client.post(
        COVERAGE_URL,
        json=coverage_payload(team["id"], absence.id, substitute.id),
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 201
    result = response.json()
    assert result["teamId"] == team["id"]
    assert result["absenceId"] == absence.id
    assert result["substituteEmployeeId"] == substitute.id
    assert result["startDate"] == START.isoformat()
    assert result["endDate"] == END.isoformat()
    assert result["status"] == "PLANNED"


def test_team_lead_can_retrieve_coverage_plan(client, db, make_employee):
    team, lead, absence, substitute = create_valid_setup(
        client, db, make_employee
    )

    create_response = client.post(
        COVERAGE_URL,
        json=coverage_payload(team["id"], absence.id, substitute.id),
        headers=headers("TEAM_LEAD", lead.id),
    )
    assert create_response.status_code == 201

    plan_id = create_response.json()["id"]

    response = client.get(
        f"{COVERAGE_URL}/{plan_id}",
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 200
    assert response.json()["id"] == plan_id


def test_team_lead_can_list_team_coverage_plans(client, db, make_employee):
    team, lead, absence, substitute = create_valid_setup(
        client, db, make_employee
    )

    create_response = client.post(
        COVERAGE_URL,
        json=coverage_payload(team["id"], absence.id, substitute.id),
        headers=headers("TEAM_LEAD", lead.id),
    )
    assert create_response.status_code == 201

    response = client.get(
        f"{TEAMS_URL}/{team['id']}/coverage-plans",
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["absenceId"] == absence.id


def test_ordinary_employee_cannot_create_coverage_plan(
    client, db, make_employee
):
    team, lead, absence, substitute = create_valid_setup(
        client, db, make_employee
    )

    response = client.post(
        COVERAGE_URL,
        json=coverage_payload(team["id"], absence.id, substitute.id),
        headers=headers("EMPLOYEE", substitute.id),
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_lead_of_another_team_cannot_access_coverage_plans(
    client, db, make_employee
):
    team, lead, absence, substitute = create_valid_setup(
        client, db, make_employee
    )
    other_team, other_lead = create_team(
        client, make_employee, name="Other Coverage Team"
    )

    response = client.get(
        f"{TEAMS_URL}/{team['id']}/coverage-plans",
        headers=headers("TEAM_LEAD", other_lead.id),
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_pending_absence_cannot_have_coverage_plan(
    client, db, make_employee
):
    team, lead = create_team(client, make_employee)
    absent_employee = make_employee(team_id=team["id"])
    substitute = make_employee(team_id=team["id"])

    absence_type = create_absence_type(db)
    absence = create_absence(
        db,
        absent_employee.id,
        absence_type,
        status=AbsenceRequestStatus.PENDING,
    )

    response = client.post(
        COVERAGE_URL,
        json=coverage_payload(team["id"], absence.id, substitute.id),
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INVALID_STATUS"


def test_substitute_from_another_team_is_rejected(
    client, db, make_employee
):
    team, lead, absence, _ = create_valid_setup(
        client, db, make_employee
    )
    other_team, _ = create_team(
        client, make_employee, name="Different Substitute Team"
    )
    substitute = make_employee(team_id=other_team["id"])

    response = client.post(
        COVERAGE_URL,
        json=coverage_payload(team["id"], absence.id, substitute.id),
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_inactive_substitute_is_rejected(client, db, make_employee):
    team, lead, absence, _ = create_valid_setup(
        client, db, make_employee
    )
    inactive_substitute = make_employee(
        team_id=team["id"],
        status=EmployeeStatus.INACTIVE,
    )

    response = client.post(
        COVERAGE_URL,
        json=coverage_payload(
            team["id"], absence.id, inactive_substitute.id
        ),
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_substitute_with_overlapping_approved_absence_is_rejected(
    client, db, make_employee
):
    team, lead, absence, substitute = create_valid_setup(
        client, db, make_employee
    )
    absence_type = db.get(AbsenceType, absence.absence_type_id)

    create_absence(
        db,
        substitute.id,
        absence_type,
        status=AbsenceRequestStatus.APPROVED,
    )

    response = client.post(
        COVERAGE_URL,
        json=coverage_payload(team["id"], absence.id, substitute.id),
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_coverage_dates_must_be_within_approved_absence(
    client, db, make_employee
):
    team, lead, absence, substitute = create_valid_setup(
        client, db, make_employee
    )

    payload = coverage_payload(team["id"], absence.id, substitute.id)
    payload["startDate"] = "2026-12-09"

    response = client.post(
        COVERAGE_URL,
        json=payload,
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_unknown_coverage_plan_returns_404(client, make_employee):
    team, lead = create_team(client, make_employee)

    response = client.get(
        f"{COVERAGE_URL}/999",
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
