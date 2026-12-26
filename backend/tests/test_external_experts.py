"""Tests for external expert requests to Group 6 (Member 3, Sprint 3, US-S3-02).

PURPOSE
A fake Group 6 answers like the real one (contract 0.13.0-draft), so no network is used:
- 201 + requestId for a new sourceReference, 200 + the same requestId for a repeated one
- 401 for a wrong API key, 404 for an unknown role
We check the split of a gap into positions, the body we send, retry after a failure,
and who may use the endpoints.
"""

import json
import uuid
from datetime import date
from decimal import Decimal

import pytest

from app.services import external_expert_service, group6_client
from app.services.group6_client import HttpResult
from tests.conftest import headers

TEAMS_URL = "/api/v1/teams"
KEY = "test-group3-key"
TODAY = date.today()
START = date(TODAY.year + 1, 3, 1)        # a Monday-to-Friday period in the future
END = date(TODAY.year + 1, 3, 31)


class FakeGroup6:
    """Behaves like Group 6's POST /api/requests and GET /api/catalogue."""

    def __init__(self):
        self.calls = []
        self.by_reference = {}
        self.down = False

    def set_status(self, request_id, status, reason=None):
        """Group 6's Sourcing Manager approves / rejects / sends a request."""
        for stored in self.by_reference.values():
            if stored["requestId"] == request_id:
                stored["status"] = status
                stored["rejectionReason"] = reason

    def __call__(self, method, url, hdrs, body):
        if self.down:
            raise OSError("connection refused")
        payload = json.loads(body) if body else None
        self.calls.append((method, url, hdrs, payload))
        if hdrs.get("X-API-Key") != KEY:
            return HttpResult(401, b'{"detail": "Invalid API key"}')
        if method == "GET" and url.endswith("/api/catalogue"):
            return HttpResult(200, json.dumps({"categories": [{"id": "c1", "name": "Development",
                              "roles": [{"id": "role-java", "name": "Java Developer"}]}]}).encode())
        if method == "GET" and "/api/requests/" in url:
            request_id = url.rsplit("/", 1)[1]
            for stored in self.by_reference.values():
                if stored["requestId"] == request_id:
                    return HttpResult(200, json.dumps(stored).encode())
            return HttpResult(404, b'{"detail": "Request not found"}')
        if method == "POST" and url.endswith("/api/requests"):
            if payload["roleId"] == "unknown-role":
                return HttpResult(404, b'{"detail": "Role not found"}')
            ref = payload["sourceReference"]
            if ref in self.by_reference:
                return HttpResult(200, json.dumps(self.by_reference[ref]).encode())
            created = {"requestId": str(uuid.uuid4()), "status": "DRAFT", "roleName": "Java Developer", **payload}
            self.by_reference[ref] = created
            return HttpResult(201, json.dumps(created).encode())
        return HttpResult(500, b"")


@pytest.fixture
def group6(monkeypatch):
    fake = FakeGroup6()
    monkeypatch.setenv("GROUP6_BASE_URL", "https://group6.example/")
    monkeypatch.setenv("GROUP6_API_KEY", KEY)
    monkeypatch.setenv("GROUP6_REFERENCE_PREFIX", "test")
    group6_client.set_sender(fake)
    yield fake
    group6_client.set_sender(None)


def create_team(client, make_employee, name="Gap Team"):
    lead = make_employee()
    r = client.post(TEAMS_URL, json={"name": name, "minRequiredFte": 3.0}, headers=headers("TEAM_LEAD", lead.id))
    assert r.status_code == 201
    return r.json(), lead


def body(**changes):
    data = {
        "roleId": "role-java",
        "seniorityLevel": "SENIOR",
        "startDate": START.isoformat(),
        "endDate": END.isoformat(),
        "fte": 1.5,
        "responseDeadline": date(TODAY.year + 1, 2, 10).isoformat(),
    }
    data.update(changes)
    return data


def url(team_id):
    return f"{TEAMS_URL}/{team_id}/external-expert-requests"


# ---------- splitting ----------

@pytest.mark.parametrize("gap, expected", [
    ("0.5", ["0.5"]), ("1.0", ["1.0"]), ("1.5", ["1.0", "0.5"]), ("2.0", ["1.0", "1.0"]),
])
def test_gap_is_split_into_full_and_part_time_positions(gap, expected):
    assert external_expert_service.split_into_positions(Decimal(gap)) == [Decimal(x) for x in expected]


def test_only_steps_of_half_fte_are_allowed(client, make_employee, group6):
    team, lead = create_team(client, make_employee)
    r = client.post(url(team["id"]), json=body(fte=0.3), headers=headers("TEAM_LEAD", lead.id))
    assert r.status_code == 400
    assert group6.calls == []


# ---------- happy path ----------

def test_gap_of_one_and_a_half_creates_two_requests_at_group6(client, make_employee, group6):
    team, lead = create_team(client, make_employee)

    r = client.post(url(team["id"]), json=body(), headers=headers("TEAM_LEAD", lead.id))

    assert r.status_code == 201
    rows = r.json()
    assert [row["fte"] for row in rows] == ["1.00", "0.50"]
    assert all(row["status"] == "DRAFT" and row["group6RequestId"] for row in rows)
    assert rows[0]["gapReference"] == rows[1]["gapReference"]
    assert rows[0]["sourceReference"].endswith("-1") and rows[1]["sourceReference"].endswith("-2")
    assert rows[0]["sourceReference"].startswith("test-gap-")
    assert rows[0]["roleName"] == "Java Developer"
    assert len(group6.calls) == 2


def test_body_sent_to_group6_follows_the_contract(client, make_employee, group6):
    team, lead = create_team(client, make_employee)
    client.post(url(team["id"]), json=body(fte=1.0), headers=headers("TEAM_LEAD", lead.id))

    method, called_url, hdrs, sent = group6.calls[0]
    assert method == "POST" and called_url == "https://group6.example/api/requests"
    assert hdrs["X-API-Key"] == KEY
    working_days = external_expert_service.working_days(START, END)
    assert sent == {
        "source": "GROUP3_CAPACITY_GAP",
        "sourceReference": sent["sourceReference"],
        "teamId": str(team["id"]),
        "roleId": "role-java",
        "seniorityLevel": "SENIOR",
        "startDate": START.isoformat(),
        "endDate": END.isoformat(),
        "fte": 1.0,
        "volumePersonDays": float(working_days),
        "responseDeadline": date(TODAY.year + 1, 2, 10).isoformat(),
    }


def test_team_lead_and_hr_can_list_the_requests(client, make_employee, group6):
    team, lead = create_team(client, make_employee)
    client.post(url(team["id"]), json=body(), headers=headers("TEAM_LEAD", lead.id))

    assert len(client.get(url(team["id"]), headers=headers("TEAM_LEAD", lead.id)).json()) == 2
    assert len(client.get(url(team["id"]), headers=headers("HR_ADMIN", 999)).json()) == 2


# ---------- failures and retry ----------

def test_group6_down_keeps_the_request_and_retry_sends_it(client, make_employee, group6):
    team, lead = create_team(client, make_employee)
    group6.down = True

    r = client.post(url(team["id"]), json=body(fte=1.0), headers=headers("TEAM_LEAD", lead.id))

    assert r.status_code == 201
    row = r.json()[0]
    assert row["status"] == "NOT_SENT"
    assert row["group6RequestId"] is None
    assert "cannot be reached" in row["lastError"]

    group6.down = False
    r = client.post(f"/api/v1/external-expert-requests/{row['id']}/retry", headers=headers("TEAM_LEAD", lead.id))
    assert r.status_code == 200
    assert r.json()["status"] == "DRAFT"
    assert r.json()["lastError"] is None


def test_retry_of_a_sent_request_is_refused(client, make_employee, group6):
    team, lead = create_team(client, make_employee)
    row = client.post(url(team["id"]), json=body(fte=1.0), headers=headers("TEAM_LEAD", lead.id)).json()[0]

    r = client.post(f"/api/v1/external-expert-requests/{row['id']}/retry", headers=headers("TEAM_LEAD", lead.id))
    assert r.status_code == 409


def test_same_source_reference_twice_gives_the_same_group6_request(group6):
    payload = {"source": "GROUP3_CAPACITY_GAP", "sourceReference": "test-gap-x-1", "roleId": "role-java"}
    first = group6_client.create_request(payload)
    second = group6_client.create_request(payload)
    assert first["requestId"] == second["requestId"]


def test_role_refused_by_group6_is_shown_as_error(client, make_employee, group6):
    team, lead = create_team(client, make_employee)
    row = client.post(url(team["id"]), json=body(fte=1.0, roleId="unknown-role"),
                      headers=headers("TEAM_LEAD", lead.id)).json()[0]
    assert row["status"] == "NOT_SENT"
    assert "Role not found" in row["lastError"]


def test_wrong_key_is_shown_without_the_key(client, make_employee, group6, monkeypatch):
    team, lead = create_team(client, make_employee)
    monkeypatch.setenv("GROUP6_API_KEY", "wrong-key")
    row = client.post(url(team["id"]), json=body(fte=1.0), headers=headers("TEAM_LEAD", lead.id)).json()[0]
    assert row["status"] == "NOT_SENT"
    assert "API key" in row["lastError"]
    assert "wrong-key" not in row["lastError"]


def test_not_configured_is_a_clear_error(client, make_employee, monkeypatch):
    monkeypatch.delenv("GROUP6_BASE_URL", raising=False)
    monkeypatch.delenv("GROUP6_API_KEY", raising=False)
    team, lead = create_team(client, make_employee)
    row = client.post(url(team["id"]), json=body(fte=0.5), headers=headers("TEAM_LEAD", lead.id)).json()[0]
    assert row["status"] == "NOT_SENT"
    assert "not configured" in row["lastError"]


# ---------- validation and access ----------

@pytest.mark.parametrize("changes", [
    {"endDate": START.isoformat()},                                       # end not after start
    {"responseDeadline": START.isoformat()},                              # deadline not before start
    {"responseDeadline": date(TODAY.year - 1, 1, 10).isoformat()},        # deadline in the past
    {"seniorityLevel": "MASTER"},                                         # unknown level
], ids=["end_not_after_start", "deadline_not_before_start", "deadline_past", "bad_level"])
def test_invalid_input_is_refused_and_nothing_is_sent(client, make_employee, group6, changes):
    team, lead = create_team(client, make_employee)
    r = client.post(url(team["id"]), json=body(**changes), headers=headers("TEAM_LEAD", lead.id))
    assert r.status_code in (400, 422)
    assert group6.calls == []


def test_only_the_lead_of_the_team_can_request(client, make_employee, group6):
    team, lead = create_team(client, make_employee)
    other = make_employee()
    assert client.post(url(team["id"]), json=body(), headers=headers("TEAM_LEAD", other.id)).status_code == 403
    assert client.post(url(team["id"]), json=body(), headers=headers("EMPLOYEE", lead.id)).status_code == 403
    assert client.post(url(team["id"]), json=body(), headers=headers("HR_ADMIN", lead.id)).status_code == 403
    assert group6.calls == []


def test_employee_cannot_list(client, make_employee, group6):
    team, lead = create_team(client, make_employee)
    assert client.get(url(team["id"]), headers=headers("EMPLOYEE", lead.id)).status_code == 403


def test_catalogue_comes_from_group6(client, make_employee, group6):
    lead = make_employee()
    r = client.get("/api/v1/external-experts/catalogue", headers=headers("TEAM_LEAD", lead.id))
    assert r.status_code == 200
    assert r.json()["categories"][0]["roles"][0]["id"] == "role-java"


def test_catalogue_when_group6_is_down(client, make_employee, group6):
    group6.down = True
    lead = make_employee()
    r = client.get("/api/v1/external-experts/catalogue", headers=headers("TEAM_LEAD", lead.id))
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "GROUP6_UNAVAILABLE"


# ---------- US-S3-03: status from Group 6 ----------

def refresh_url(team_id):
    return f"{TEAMS_URL}/{team_id}/external-expert-requests/refresh-status"


def test_refresh_takes_the_new_status_and_the_rejection_reason(client, make_employee, group6):
    team, lead = create_team(client, make_employee)
    full, part = client.post(url(team["id"]), json=body(), headers=headers("TEAM_LEAD", lead.id)).json()
    group6.set_status(full["group6RequestId"], "APPROVED")
    group6.set_status(part["group6RequestId"], "REJECTED", "No budget for part-time experts")

    r = client.post(refresh_url(team["id"]), headers=headers("TEAM_LEAD", lead.id))

    assert r.status_code == 200
    result = r.json()
    assert (result["checked"], result["changed"], result["failed"]) == (2, 2, 0)
    by_id = {row["id"]: row for row in result["requests"]}
    assert by_id[full["id"]]["status"] == "APPROVED"
    assert by_id[part["id"]]["status"] == "REJECTED"
    assert by_id[part["id"]]["rejectionReason"] == "No budget for part-time experts"
    assert by_id[full["id"]]["statusCheckedAt"] is not None


def test_final_and_not_sent_requests_are_not_asked_again(client, make_employee, group6):
    team, lead = create_team(client, make_employee)
    full, part = client.post(url(team["id"]), json=body(), headers=headers("TEAM_LEAD", lead.id)).json()
    group6.set_status(full["group6RequestId"], "ORDERED")
    client.post(refresh_url(team["id"]), headers=headers("TEAM_LEAD", lead.id))   # full becomes ORDERED
    group6.down = True
    client.post(url(team["id"]), json=body(fte=0.5), headers=headers("TEAM_LEAD", lead.id))  # NOT_SENT
    group6.down = False
    calls_before = len(group6.calls)

    result = client.post(refresh_url(team["id"]), headers=headers("TEAM_LEAD", lead.id)).json()

    assert result["checked"] == 1                     # only the DRAFT part-time request
    asked = [c for c in group6.calls[calls_before:] if c[0] == "GET"]
    assert len(asked) == 1 and asked[0][1].endswith(part["group6RequestId"])


def test_group6_down_keeps_the_old_status(client, make_employee, group6):
    team, lead = create_team(client, make_employee)
    client.post(url(team["id"]), json=body(), headers=headers("TEAM_LEAD", lead.id))
    group6.down = True

    result = client.post(refresh_url(team["id"]), headers=headers("TEAM_LEAD", lead.id)).json()

    assert result["failed"] == 1 and result["changed"] == 0
    assert "cannot be reached" in result["message"]
    assert all(row["status"] == "DRAFT" for row in result["requests"])


def test_hr_can_refresh_but_an_employee_cannot(client, make_employee, group6):
    team, lead = create_team(client, make_employee)
    assert client.post(refresh_url(team["id"]), headers=headers("HR_ADMIN", 999)).status_code == 200
    assert client.post(refresh_url(team["id"]), headers=headers("EMPLOYEE", lead.id)).status_code == 403