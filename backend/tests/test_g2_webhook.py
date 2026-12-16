import pytest

from app.models.g2_employee_record import G2EmployeeRecord

URL = "/api/v1/integrations/employees/22222222-2222-2222-2222-222222222222"
KEY = {"X-Api-Key": "test-key"}
FIRST = {"firstName": "Alex", "startDate": "2027-01-04"}


@pytest.fixture(autouse=True)
def api_key(monkeypatch):
    monkeypatch.setenv("G2_API_KEY", "test-key")


def test_follow_up_patch_adds_the_email(client, db):
    first = client.patch(URL, json=FIRST, headers=KEY)
    second = client.patch(URL, json={"email": "alex@example.com"}, headers=KEY)

    assert (first.status_code, first.json()["created"]) == (201, True)
    assert (second.status_code, second.json()["created"]) == (200, False)
    record = db.query(G2EmployeeRecord).one()
    assert record.data == {**FIRST, "email": "alex@example.com"}


@pytest.mark.parametrize("headers", [{}, {"X-Api-Key": "wrong"}])
def test_missing_or_wrong_key_is_rejected(client, db, headers):
    assert client.patch(URL, json=FIRST, headers=headers).status_code == 401
    assert db.query(G2EmployeeRecord).count() == 0


def test_unconfigured_key_rejects_everything(client, monkeypatch):
    monkeypatch.delenv("G2_API_KEY")

    assert client.patch(URL, json=FIRST, headers=KEY).status_code == 401


@pytest.mark.parametrize("body", [{}, [], "text"])
def test_body_must_be_a_non_empty_object(client, body):
    response = client.patch(URL, json=body, headers=KEY)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
