"""Tests for the expert events from Group 6 (Member 3, Sprint 3, US-S3-01).

PURPOSE
A fake Group 6 sends events like the real one (contract 0.13.0-draft, US-11):
ExternalExpertSelected / Changed / Cancelled with orderId, expertId, dates, requestId,
idempotencyKey, read with GET /api/events?after_id=... . We check that
- a selected expert is stored and adds its fte (from OUR request) to the team capacity,
- an extension moves the end date, a cancellation removes or shortens the capacity,
- the same event is never applied twice, and the next call continues after the last one,
- events for requests that are not ours are ignored,
- Group 6 being down changes nothing.
"""

import json
from datetime import date, timedelta
from decimal import Decimal
from urllib.parse import parse_qs, urlparse

import pytest

from app.services import group6_client
from app.services.capacity_service import get_team_daily_capacity
from app.services.group6_client import HttpResult
from tests.conftest import headers

KEY = "test-group3-key"
TODAY = date.today()
START = date(TODAY.year + 1, 3, 1)
END = date(TODAY.year + 1, 3, 31)
SYNC_URL = "/api/v1/external-experts/sync-events"


class FakeGroup6:
    """POST /api/requests (to create our requests) and GET /api/events."""

    def __init__(self):
        self.events = []
        self.request_ids = iter(f"req-{n}" for n in range(1, 100))
        self.down = False
        self.event_calls = []

    def add_event(self, event_type, request_id, order_id="ord-1", key=None, **fields):
        feed_id = len(self.events) + 1
        kind = {"ExternalExpertSelected": "SELECTED", "ExternalExpertChanged": "CHANGED",
                "ExternalExpertCancelled": "CANCELLED"}.get(event_type, "OTHER")
        self.events.append({
            "id": feed_id,
            "eventId": f"evt-{feed_id}",
            "eventType": event_type,
            "occurredAt": "2027-02-20T10:00:00Z",
            "version": 1,
            "requestId": request_id,
            "orderId": order_id,
            "expertId": "exp-42",
            "roleId": "role-java",
            "roleName": "Java Developer",
            "seniorityLevel": "SENIOR",
            "startDate": START.isoformat(),
            "endDate": END.isoformat(),
            "idempotencyKey": key or f"{order_id}:{kind}:{feed_id}",
            **fields,
        })

    def __call__(self, method, url, hdrs, body):
        if self.down:
            raise OSError("connection refused")
        if hdrs.get("X-API-Key") != KEY:
            return HttpResult(401, b'{"detail": "Invalid API key"}')
        if method == "POST" and url.endswith("/api/requests"):
            payload = json.loads(body)
            return HttpResult(201, json.dumps({"requestId": next(self.request_ids), "status": "DRAFT",
                                               **payload}).encode())
        if method == "GET" and "/api/events" in url:
            query = parse_qs(urlparse(url).query)
            after = int(query["after_id"][0])
            limit = int(query["limit"][0])
            self.event_calls.append(after)
            newer = [e for e in self.events if e["id"] > after][:limit]
            return HttpResult(200, json.dumps(newer).encode())
        return HttpResult(500, b"")


@pytest.fixture
def group6(monkeypatch):
    fake = FakeGroup6()
    monkeypatch.setenv("GROUP6_BASE_URL", "https://group6.example")
    monkeypatch.setenv("GROUP6_API_KEY", KEY)
    monkeypatch.delenv("GROUP6_EVENT_API_KEY", raising=False)
    group6_client.set_sender(fake)
    yield fake
    group6_client.set_sender(None)


def team_with_request(client, make_employee, fte=1.0):
    """A team with min 3.0 FTE and one external request already at Group 6."""
    lead = make_employee()
    team = client.post("/api/v1/teams", json={"name": "Gap Team", "minRequiredFte": 3.0},
                       headers=headers("TEAM_LEAD", lead.id)).json()
    rows = client.post(f"/api/v1/teams/{team['id']}/external-expert-requests", json={
        "roleId": "role-java", "seniorityLevel": "SENIOR", "startDate": START.isoformat(),
        "endDate": END.isoformat(), "fte": fte,
        "responseDeadline": (START - timedelta(days=14)).isoformat(),
    }, headers=headers("TEAM_LEAD", lead.id)).json()
    return team, lead, rows


def sync(client, lead):
    r = client.post(SYNC_URL, headers=headers("TEAM_LEAD", lead.id))
    assert r.status_code == 200
    return r.json()


def experts(client, team, lead):
    return client.get(f"/api/v1/teams/{team['id']}/external-experts", headers=headers("TEAM_LEAD", lead.id)).json()


def first_working_day_external_fte(db, team):
    day = START
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return get_team_daily_capacity(db, team["id"], day, day)[0]


def test_selected_expert_is_stored_and_adds_capacity(client, db, make_employee, group6):
    team, lead, rows = team_with_request(client, make_employee, fte=1.0)
    group6.add_event("ExternalExpertSelected", rows[0]["group6RequestId"])

    result = sync(client, lead)

    assert (result["received"], result["applied"], result["ignored"], result["duplicates"]) == (1, 1, 0, 0)
    [expert] = experts(client, team, lead)
    assert expert["status"] == "ACTIVE"
    assert expert["fte"] == "1.00"                       # from our request
    assert expert["expertId"] == "exp-42" and expert["orderId"] == "ord-1"
    day = first_working_day_external_fte(db, team)
    assert day["external_fte"] == Decimal("1.00")
    assert day["available_fte"] == day["baseline_fte"] - day["absent_fte"] + Decimal("1.00")
    # our request is now ORDERED
    listed = client.get(f"/api/v1/teams/{team['id']}/external-expert-requests",
                        headers=headers("TEAM_LEAD", lead.id)).json()
    assert listed[0]["status"] == "ORDERED"


def test_part_time_position_adds_half_fte(client, db, make_employee, group6):
    team, lead, rows = team_with_request(client, make_employee, fte=0.5)
    group6.add_event("ExternalExpertSelected", rows[0]["group6RequestId"])
    sync(client, lead)
    assert first_working_day_external_fte(db, team)["external_fte"] == Decimal("0.50")


def test_same_event_twice_is_applied_once(client, db, make_employee, group6):
    team, lead, rows = team_with_request(client, make_employee)
    group6.add_event("ExternalExpertSelected", rows[0]["group6RequestId"], key="ord-1:SELECTED:1")
    group6.add_event("ExternalExpertSelected", rows[0]["group6RequestId"], key="ord-1:SELECTED:1")  # Group 6 retry

    result = sync(client, lead)

    assert (result["applied"], result["duplicates"]) == (1, 1)
    assert len(experts(client, team, lead)) == 1
    assert first_working_day_external_fte(db, team)["external_fte"] == Decimal("1.00")


def test_next_call_continues_after_the_last_event(client, make_employee, group6):
    team, lead, rows = team_with_request(client, make_employee)
    group6.add_event("ExternalExpertSelected", rows[0]["group6RequestId"])
    sync(client, lead)

    result = sync(client, lead)

    assert result["received"] == 0
    assert group6.event_calls == [0, 1]                  # second call asked after_id=1


def test_extension_moves_the_end_date(client, make_employee, group6):
    team, lead, rows = team_with_request(client, make_employee)
    request_id = rows[0]["group6RequestId"]
    new_end = END + timedelta(days=30)
    group6.add_event("ExternalExpertSelected", request_id)
    group6.add_event("ExternalExpertChanged", request_id, endDate=new_end.isoformat())

    sync(client, lead)

    [expert] = experts(client, team, lead)
    assert expert["endDate"] == new_end.isoformat()
    assert expert["status"] == "ACTIVE"
    assert expert["lastEventType"] == "ExternalExpertChanged"


def test_cancelled_expert_no_longer_counts(client, db, make_employee, group6):
    team, lead, rows = team_with_request(client, make_employee)
    request_id = rows[0]["group6RequestId"]
    group6.add_event("ExternalExpertSelected", request_id)
    group6.add_event("ExternalExpertCancelled", request_id)

    sync(client, lead)

    [expert] = experts(client, team, lead)
    assert expert["status"] == "CANCELLED"
    assert first_working_day_external_fte(db, team)["external_fte"] == Decimal("0.00")


def test_ended_early_counts_until_the_last_day(client, db, make_employee, group6):
    team, lead, rows = team_with_request(client, make_employee)
    request_id = rows[0]["group6RequestId"]
    last_day = START + timedelta(days=9)
    group6.add_event("ExternalExpertSelected", request_id)
    group6.add_event("ExternalExpertCancelled", request_id, endDate=last_day.isoformat())

    sync(client, lead)

    [expert] = experts(client, team, lead)
    assert expert["status"] == "ENDED_EARLY" and expert["endDate"] == last_day.isoformat()
    after = get_team_daily_capacity(db, team["id"], last_day + timedelta(days=1), END)
    assert all(day["external_fte"] == Decimal("0.00") for day in after)


def test_events_for_other_requests_are_ignored(client, make_employee, group6):
    team, lead, rows = team_with_request(client, make_employee)
    group6.add_event("ExternalExpertSelected", "request-of-the-laptop-or-another-group")
    group6.add_event("RequestStatusChanged", rows[0]["group6RequestId"])

    result = sync(client, lead)

    assert (result["applied"], result["ignored"]) == (0, 2)
    assert experts(client, team, lead) == []


def test_group6_down_changes_nothing(client, make_employee, group6):
    team, lead, rows = team_with_request(client, make_employee)
    group6.add_event("ExternalExpertSelected", rows[0]["group6RequestId"])
    group6.down = True

    result = sync(client, lead)

    assert result["received"] == 0
    assert "cannot be reached" in result["message"]
    assert experts(client, team, lead) == []


def test_event_key_can_be_a_separate_event_reader_key(client, make_employee, group6, monkeypatch):
    team, lead, rows = team_with_request(client, make_employee)
    group6.add_event("ExternalExpertSelected", rows[0]["group6RequestId"])
    monkeypatch.setenv("GROUP6_EVENT_API_KEY", "wrong-event-key")

    result = sync(client, lead)

    assert "EVENT_READER" in result["message"]
    assert "wrong-event-key" not in result["message"]


def test_access_rules(client, make_employee, group6):
    team, lead, rows = team_with_request(client, make_employee)
    employee = make_employee()
    assert client.post(SYNC_URL, headers=headers("EMPLOYEE", employee.id)).status_code == 403
    assert client.post(SYNC_URL, headers=headers("HR_ADMIN", 999)).status_code == 200
    assert client.get(f"/api/v1/teams/{team['id']}/external-experts",
                      headers=headers("EMPLOYEE", employee.id)).status_code == 403
    assert client.get(f"/api/v1/teams/{team['id']}/external-experts",
                      headers=headers("HR_ADMIN", 999)).status_code == 200