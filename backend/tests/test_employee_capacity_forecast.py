
from datetime import date
from decimal import Decimal

from app.models import (
    AbsenceRequest,
    AbsenceRequestStatus,
    AbsenceType,
)
from tests.conftest import headers


URL = "/api/v1/integrations/employee-capacity/teams"


def create_forecast_team(client, make_employee):
    lead = make_employee()

    response = client.post(
        "/api/v1/teams",
        json={
            "name": "Forecast Test Team",
            "minRequiredFte": 1.50,
        },
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 201
    return response.json(), lead


def create_absence_type(db):
    absence_type = AbsenceType(
        code="FORECAST_TEST",
        name="Private Leave Type",
        affects_capacity=True,
    )
    db.add(absence_type)
    db.commit()
    db.refresh(absence_type)
    return absence_type


def add_forecast_absence(
    db, employee_id, absence_type_id, status, start, end
):
    absence = AbsenceRequest(
        employee_id=employee_id,
        absence_type_id=absence_type_id,
        start_date=start,
        end_date=end,
        status=status,
        employee_comment="Private employee comment",
    )
    db.add(absence)
    db.commit()
    db.refresh(absence)
    return absence


def forecast_request(client, team_id, role, employee_id):
    return client.get(
        f"{URL}/{team_id}",
        params={
            "start_date": "2026-12-07",
            "end_date": "2026-12-11",
        },
        headers=headers(role, employee_id),
    )


def test_team_lead_can_access_own_team_forecast(
    client, make_employee
):
    team, lead = create_forecast_team(client, make_employee)

    response = forecast_request(
        client, team["id"], "TEAM_LEAD", lead.id
    )

    assert response.status_code == 200
    assert response.json()["teamId"] == team["id"]


def test_hr_admin_can_access_team_forecast(
    client, make_employee
):
    team, _ = create_forecast_team(client, make_employee)

    response = forecast_request(
        client, team["id"], "HR_ADMIN", 999
    )

    assert response.status_code == 200


def test_ordinary_employee_cannot_access_forecast(
    client, make_employee
):
    team, _ = create_forecast_team(client, make_employee)
    employee = make_employee(team_id=team["id"])

    response = forecast_request(
        client, team["id"], "EMPLOYEE", employee.id
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"



def test_lead_of_another_team_cannot_access_forecast(
    client, make_employee
):
    team, _ = create_forecast_team(client, make_employee)

    other_lead = make_employee()

    other_team_response = client.post(
        "/api/v1/teams",
        json={
            "name": "Other Forecast Test Team",
            "minRequiredFte": 1.0,
        },
        headers=headers("TEAM_LEAD", other_lead.id),
    )

    assert other_team_response.status_code == 201

    response = forecast_request(
        client, team["id"], "TEAM_LEAD", other_lead.id
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_forecast_contains_only_approved_absences_and_fte_impact(
    client, db, make_employee
):
    team, lead = create_forecast_team(client, make_employee)

    member = make_employee(team_id=team["id"])
    member.working_time_share = Decimal("0.50")
    db.commit()

    absence_type = create_absence_type(db)

    approved = add_forecast_absence(
        db,
        member.id,
        absence_type.id,
        AbsenceRequestStatus.APPROVED,
        date(2026, 12, 8),
        date(2026, 12, 9),
    )

    add_forecast_absence(
        db,
        member.id,
        absence_type.id,
        AbsenceRequestStatus.PENDING,
        date(2026, 12, 10),
        date(2026, 12, 10),
    )

    response = forecast_request(
        client, team["id"], "TEAM_LEAD", lead.id
    )

    assert response.status_code == 200

    data = response.json()
    assert len(data["absences"]) == 1

    absence = data["absences"][0]

    assert absence["absenceId"] == approved.id
    assert absence["employeeId"] == member.id
    assert absence["teamId"] == team["id"]
    assert absence["status"] == "APPROVED"
    assert Decimal(absence["fteImpact"]) == Decimal("0.50")


def test_forecast_does_not_expose_private_absence_details(
    client, db, make_employee
):
    team, lead = create_forecast_team(client, make_employee)
    member = make_employee(team_id=team["id"])

    absence_type = create_absence_type(db)

    add_forecast_absence(
        db,
        member.id,
        absence_type.id,
        AbsenceRequestStatus.APPROVED,
        date(2026, 12, 8),
        date(2026, 12, 9),
    )

    response = forecast_request(
        client, team["id"], "TEAM_LEAD", lead.id
    )

    assert response.status_code == 200

    payload = response.text

    assert "Private Leave Type" not in payload
    assert "Private employee comment" not in payload
    assert "First2" not in payload
    assert "Last2" not in payload

    absence = response.json()["absences"][0]

    assert "absenceType" not in absence
    assert "employeeComment" not in absence
    assert "displayName" not in absence


def test_unknown_team_returns_404(client):
    response = forecast_request(
        client, 999, "HR_ADMIN", 999
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_invalid_date_range_returns_400(
    client, make_employee
):
    team, lead = create_forecast_team(client, make_employee)

    response = client.get(
        f"{URL}/{team['id']}",
        params={
            "start_date": "2026-12-11",
            "end_date": "2026-12-07",
        },
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
