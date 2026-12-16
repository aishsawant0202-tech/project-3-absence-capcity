import pytest

from app.models.g2_new_employee_event import G2NewEmployeeEvent

URL = "/api/v1/integrations/g2/new-employee"
KEY = {"X-Api-Key": "test-key"}
EVENT = {
    "eventId": "11111111-1111-1111-1111-111111111111",
    "eventType": "NewEmployeeRegistered",
    "version": 1,
    "employeeId": "22222222-2222-2222-2222-222222222222",
    "department": "Sales",
    "startDate": "2027-01-04",
    "vacationDaysPerYear": 30,
}


@pytest.fixture(autouse=True)
def api_key(monkeypatch):
    monkeypatch.setenv("G2_API_KEY", "test-key")


def test_event_is_stored_once(client, db):
    first = client.post(URL, json=EVENT, headers=KEY)
    second = client.post(URL, json=EVENT, headers=KEY)

    assert (first.status_code, first.json()["duplicate"]) == (202, False)
    assert (second.status_code, second.json()["duplicate"]) == (202, True)
    assert db.query(G2NewEmployeeEvent).count() == 1


@pytest.mark.parametrize("headers", [{}, {"X-Api-Key": "wrong"}])
def test_missing_or_wrong_key_is_rejected(client, db, headers):
    response = client.post(URL, json=EVENT, headers=headers)

    assert response.status_code == 401
    assert db.query(G2NewEmployeeEvent).count() == 0


def test_unconfigured_key_rejects_everything(client, monkeypatch):
    monkeypatch.delenv("G2_API_KEY")

    assert client.post(URL, json=EVENT, headers=KEY).status_code == 401


def test_invalid_event_is_rejected(client):
    body = {k: v for k, v in EVENT.items() if k != "employeeId"}

    response = client.post(URL, json=body, headers=KEY)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
