
from decimal import Decimal

from app.models import Team
from tests.conftest import headers

URL = "/api/v1/teams"


def create_capacity_team(client, make_employee):
    lead = make_employee()

    response = client.post(
        URL,
        json={
            "name": "Capacity API Team",
            "minRequiredFte": 2.0,
        },
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 201
    return response.json(), lead


def test_get_team_capacity(client, make_employee):
    team, lead = create_capacity_team(client, make_employee)


    # The member is created by the fixture and committed already.
    # The API test below checks the team lead's baseline capacity.

    response = client.get(
        f"{URL}/{team['id']}/capacity",
        headers=headers("TEAM_LEAD", lead.id),
    )

    assert response.status_code == 200
    body = response.json()

    assert body["teamId"] == team["id"]
    assert body["teamName"] == "Capacity API Team"
    assert float(body["minRequiredFte"]) == 2.0
    assert float(body["assignedFte"]) == 1.0
    assert float(body["capacityGapFte"]) == -1.0
    assert body["activeEmployeeCount"] == 1

def test_get_team_capacity_unknown_team_returns_404(client):
    response = client.get(
        f"{URL}/999/capacity",
        headers=headers("HR_ADMIN", 999),
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_get_team_capacity_requires_login(client, make_employee):
    team, _ = create_capacity_team(client, make_employee)

    response = client.get(
        f"{URL}/{team['id']}/capacity"
    )

    assert response.status_code == 401


def test_employee_can_view_team_capacity(client, make_employee):
    team, _ = create_capacity_team(client, make_employee)
    employee = make_employee(team_id=team["id"])

    response = client.get(
        f"{URL}/{team['id']}/capacity",
        headers=headers("EMPLOYEE", employee.id),
    )

    assert response.status_code == 200
