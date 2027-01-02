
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

V2_URL = "/api/v1/integrations/employee-capacity/v2/teams"


def forecast_v2_request(client, team_id, role, employee_id):
    return client.get(
        f"{V2_URL}/{team_id}",
        params={
            "start_date": "2026-12-07",
            "end_date": "2026-12-11",
        },
        headers=headers(role, employee_id),
    )


def test_v2_forecast_returns_pseudonymous_employee_id(
    client, db, make_employee, monkeypatch
):
    monkeypatch.setenv(
        "GROUP5_PSEUDONYMIZATION_SECRET",
        "test-secret-for-group5",
    )

    team, lead = create_forecast_team(client, make_employee)
    absence_type = create_absence_type(db)

    add_forecast_absence(
        db=db,
        employee_id=lead.id,
        absence_type_id=absence_type.id,
        status=AbsenceRequestStatus.APPROVED,
        start=date(2026, 12, 7),
        end=date(2026, 12, 11),
    )

    response = forecast_v2_request(
        client, team["id"], "TEAM_LEAD", lead.id
    )

    assert response.status_code == 200

    data = response.json()

    assert data["contractVersion"] == "2.0"
    assert data["teamId"] == team["id"]
    assert data["periodStart"] == "2026-12-07"
    assert data["periodEnd"] == "2026-12-11"

    assert len(data["absences"]) == 1

    absence = data["absences"][0]

    assert "pseudonymousEmployeeId" in absence
    assert "employeeId" not in absence
    assert absence["pseudonymousEmployeeId"].startswith("EMP-")
    assert len(absence["pseudonymousEmployeeId"]) == 68

    assert absence["teamId"] == team["id"]
    assert absence["status"] == AbsenceRequestStatus.APPROVED.value

    assert len(data["dailyCapacity"]) > 0
    assert "availableFte" in data["dailyCapacity"][0]
    assert "minRequiredFte" in data["dailyCapacity"][0]
    assert "capacityGapFte" in data["dailyCapacity"][0]


def test_v2_forecast_requires_team_lead_or_hr_admin(
    client, db, make_employee, monkeypatch
):
    monkeypatch.setenv(
        "GROUP5_PSEUDONYMIZATION_SECRET",
        "test-secret-for-group5",
    )

    team, lead = create_forecast_team(client, make_employee)
    employee = make_employee()

    response = forecast_v2_request(
        client, team["id"], "EMPLOYEE", employee.id
    )

    assert response.status_code == 403

GROUP5_URL = "/api/v1/integrations/employee-capacity/group5/teams"


def group5_request(client, api_key=None):
    request_headers = {}

    if api_key is not None:
        request_headers["X-API-Key"] = api_key

    return client.get(
        GROUP5_URL,
        params={
            "start_date": "2026-12-07",
            "end_date": "2026-12-11",
        },
        headers=request_headers,
    )


def test_group5_endpoint_requires_api_key(client, monkeypatch):
    monkeypatch.setenv("GROUP5_API_KEY", "test-group5-secret")

    response = group5_request(client)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_group5_endpoint_rejects_invalid_api_key(client, monkeypatch):
    monkeypatch.setenv("GROUP5_API_KEY", "test-group5-secret")

    response = group5_request(client, "incorrect-key")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_group5_endpoint_rejects_request_when_server_key_is_unconfigured(
    client, monkeypatch
):
    monkeypatch.delenv("GROUP5_API_KEY", raising=False)

    response = group5_request(client, "any-key")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "GROUP5_UNAVAILABLE"


def test_group5_endpoint_returns_aggregate_capacity(
    client, make_employee, monkeypatch
):
    monkeypatch.setenv("GROUP5_API_KEY", "test-group5-secret")

    team, _ = create_forecast_team(client, make_employee)

    response = group5_request(client, "test-group5-secret")

    assert response.status_code == 200

    data = response.json()

    assert data["contractVersion"] == "3.0"
    assert data["periodStart"] == "2026-12-07"
    assert data["periodEnd"] == "2026-12-11"

    team_report = next(
        item for item in data["teams"]
        if item["teamId"] == team["id"]
    )

    assert len(team_report["dailyCapacity"]) == 5

    daily = team_report["dailyCapacity"][0]

    assert "baselineFte" in daily
    assert "absentFte" in daily
    assert "availableFte" in daily
    assert "minRequiredFte" in daily
    assert "capacityGapFte" in daily
    assert "activeEmployeeCount" in daily

    assert "absences" not in data
    assert "employeeId" not in response.text
    assert "pseudonymousEmployeeId" not in response.text