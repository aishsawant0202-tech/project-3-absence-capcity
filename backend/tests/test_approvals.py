"""Approval Management (Member 3, Module 2): AP-01 – AP-05.

GET   /api/v1/approvals/pending                 AP-01 pending requests of my team
GET   /api/v1/approvals/{id}                    AP-02 review with capacity and substitute options
PATCH /api/v1/approvals/{id}/approve | /reject  AP-03 decide; AP-04 change the substitute on approval
GET   /api/v1/approvals/history                 AP-05 recorded decisions
"""

from datetime import date
from decimal import Decimal

import pytest

from app.models import (
    AbsenceApproval,
    AbsenceEntitlement,
    AbsenceRequest,
    AbsenceRequestStatus,
    AbsenceType,
    ApprovalDecision,
    Notification,
    SystemRole,
    UserAccount,
)
from app.services.capacity_service import get_team_daily_capacity
from tests.conftest import headers

APPROVALS = "/api/v1/approvals"
TEAMS = "/api/v1/teams"

MON, FRI = date(2027, 1, 4), date(2027, 1, 8)  # one working week


# ---------- fixtures ----------

@pytest.fixture
def make_account(db):
    def _make(employee, role=SystemRole.EMPLOYEE):
        db.add(UserAccount(employee_id=employee.id, username=f"user{employee.id}",
                           password_hash="not-used-in-tests", system_role=role))
        db.commit()

    return _make


@pytest.fixture
def make_team(client, make_employee, make_account):
    """Team created through the API by its lead; min FTE 2. Returns (team_id, lead)."""
    counter = {"n": 0}

    def _make(min_fte=2):
        counter["n"] += 1
        lead = make_employee()
        make_account(lead, SystemRole.TEAM_LEAD)
        r = client.post(TEAMS, json={"name": f"Team {counter['n']}", "minRequiredFte": min_fte},
                        headers=headers("TEAM_LEAD", lead.id))
        assert r.status_code == 201
        return r.json()["id"], lead

    return _make


@pytest.fixture
def vacation(db):
    t = AbsenceType(code="VACATION", name="Vacation")
    db.add(t)
    db.commit()
    return t


def give_entitlement(db, employee, type_id, years, days=30):
    """30 days of leave per year, so the request passes the entitlement check on approval."""
    for year in years:
        exists = db.query(AbsenceEntitlement).filter_by(
            employee_id=employee.id, absence_type_id=type_id, leave_period=year).first()
        if exists is None:
            db.add(AbsenceEntitlement(employee_id=employee.id, absence_type_id=type_id,
                                      leave_period=year, allocated_amount=days))
    db.commit()


@pytest.fixture
def make_request(db, vacation):
    def _make(employee, start=MON, end=FRI, status=AbsenceRequestStatus.PENDING, substitute=None, type_id=None):
        give_entitlement(db, employee, type_id or vacation.id, {start.year, end.year})
        r = AbsenceRequest(employee_id=employee.id, absence_type_id=type_id or vacation.id,
                           start_date=start, end_date=end, status=status,
                           substitute_employee_id=substitute.id if substitute else None,
                           employee_comment="Family trip")
        db.add(r)
        db.commit()
        db.refresh(r)
        return r

    return _make


@pytest.fixture
def hr(make_employee, make_account):
    admin = make_employee()
    make_account(admin, SystemRole.HR_ADMIN)
    return headers("HR_ADMIN", admin.id)


def lead_h(lead):
    return headers("TEAM_LEAD", lead.id)


def pending_ids(client, hdrs):
    r = client.get(f"{APPROVALS}/pending", headers=hdrs)
    assert r.status_code == 200
    return [item["id"] for item in r.json()]


def approve(client, request_id, hdrs, body=None):
    return client.patch(f"{APPROVALS}/{request_id}/approve", json=body, headers=hdrs)


def reject(client, request_id, hdrs, reason="Release week"):
    return client.patch(f"{APPROVALS}/{request_id}/reject", json={"reason": reason}, headers=hdrs)


# ---------- AP-01: pending list ----------

def test_lead_sees_pending_requests_of_own_team_only(client, make_team, make_employee, make_request):
    team_id, lead = make_team()
    other_team_id, _ = make_team()
    member = make_employee(team_id=team_id)
    stranger = make_employee(team_id=other_team_id)
    mine = make_request(member)
    make_request(stranger)
    make_request(lead)  # own request -> goes to HR Admin
    make_request(member, start=date(2027, 2, 1), end=date(2027, 2, 2), status=AbsenceRequestStatus.APPROVED)

    r = client.get(f"{APPROVALS}/pending", headers=lead_h(lead))

    assert r.status_code == 200
    assert [i["id"] for i in r.json()] == [mine.id]
    item = r.json()[0]
    assert item["employeeName"] == f"{member.first_name} {member.last_name}"
    assert item["absenceTypeName"] == "Vacation"
    assert item["workingDays"] == 5


def test_pending_is_oldest_first(client, make_team, make_employee, make_request):
    team_id, lead = make_team()
    member = make_employee(team_id=team_id)
    first = make_request(member)
    second = make_request(member, start=date(2027, 3, 1), end=date(2027, 3, 1))

    assert pending_ids(client, lead_h(lead)) == [first.id, second.id]


def test_employee_cannot_list_and_login_is_required(client, make_employee):
    emp = make_employee()
    assert client.get(f"{APPROVALS}/pending", headers=headers("EMPLOYEE", emp.id)).status_code == 403
    assert client.get(f"{APPROVALS}/pending").status_code == 401


def test_lead_without_team_gets_empty_list(client, make_employee, make_account):
    promoted = make_employee()
    make_account(promoted, SystemRole.TEAM_LEAD)
    assert pending_ids(client, lead_h(promoted)) == []


def test_hr_sees_team_lead_requests_and_teamless_employees_only(client, hr, make_team, make_employee, make_request):
    team_id, lead = make_team()
    member = make_employee(team_id=team_id)
    teamless = make_employee()
    lead_request = make_request(lead)
    teamless_request = make_request(teamless)
    make_request(member)  # decided by the lead, not by HR

    assert pending_ids(client, hr) == [lead_request.id, teamless_request.id]


def test_new_lead_gets_open_requests_after_lead_change(client, hr, make_team, make_employee, make_account, make_request):
    team_id, old_lead = make_team()
    member = make_employee(team_id=team_id)
    new_lead = make_employee(team_id=team_id)
    make_account(new_lead)
    req = make_request(member)

    assert client.patch(f"{TEAMS}/{team_id}/lead", json={"teamLeadEmployeeId": new_lead.id}, headers=hr).status_code == 200

    assert pending_ids(client, lead_h(new_lead)) == [req.id]
    assert client.get(f"{APPROVALS}/pending", headers=headers("EMPLOYEE", old_lead.id)).status_code == 403


# ---------- AP-02: review ----------

def test_detail_shows_capacity_now_and_if_approved(client, make_team, make_employee, make_request):
    team_id, lead = make_team(min_fte=2)             # lead 1.0 + member 1.0 = 2.0
    member = make_employee(team_id=team_id)
    req = make_request(member)

    r = client.get(f"{APPROVALS}/{req.id}", headers=lead_h(lead))

    assert r.status_code == 200
    body = r.json()
    assert body["canDecide"] is True
    assert body["decision"] is None
    assert body["employeeComment"] == "Family trip"
    assert len(body["capacity"]) == 5
    day = body["capacity"][0]
    assert Decimal(str(day["availableFte"])) == Decimal("2")
    assert Decimal(str(day["availableIfApprovedFte"])) == Decimal("1")
    assert day["belowMinimumIfApproved"] is True


def test_detail_lists_substitutes_with_availability(client, make_team, make_employee, make_request):
    team_id, lead = make_team()
    member = make_employee(team_id=team_id)
    busy = make_employee(team_id=team_id)
    waiting = make_employee(team_id=team_id)
    make_request(busy, status=AbsenceRequestStatus.APPROVED)
    make_request(waiting)
    req = make_request(member)

    options = {o["employeeId"]: o for o in client.get(f"{APPROVALS}/{req.id}", headers=lead_h(lead)).json()["substituteOptions"]}

    assert member.id not in options
    assert options[lead.id]["available"] is True
    assert options[busy.id]["available"] is False
    assert options[waiting.id]["available"] is True and options[waiting.id]["hasPendingAbsence"] is True


def test_detail_forbidden_for_other_lead_and_404(client, make_team, make_employee, make_request):
    team_id, _ = make_team()
    _, other_lead = make_team()
    req = make_request(make_employee(team_id=team_id))

    assert client.get(f"{APPROVALS}/{req.id}", headers=lead_h(other_lead)).status_code == 403
    r = client.get(f"{APPROVALS}/99999", headers=lead_h(other_lead))
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


# ---------- AP-03: approve / reject ----------

def test_approve_records_decision_and_reduces_capacity(client, db, make_team, make_employee, make_request):
    team_id, lead = make_team()
    member = make_employee(team_id=team_id)
    req = make_request(member)

    r = approve(client, req.id, lead_h(lead), {"comment": "  Enjoy  "})

    assert r.status_code == 200
    body = r.json()
    assert body["decision"] == "APPROVED"
    assert body["approverEmployeeId"] == lead.id
    assert body["approverComment"] == "Enjoy"
    assert body["decidedAt"]
    db.expire_all()
    assert db.get(AbsenceRequest, req.id).status == AbsenceRequestStatus.APPROVED
    day = get_team_daily_capacity(db, team_id, MON, MON)[0]
    assert day["absent_fte"] == Decimal("1.00")


def test_approve_without_body(client, make_team, make_employee, make_request):
    team_id, lead = make_team()
    req = make_request(make_employee(team_id=team_id))
    assert client.patch(f"{APPROVALS}/{req.id}/approve", headers=lead_h(lead)).status_code == 200


def test_reject_requires_reason(client, db, make_team, make_employee, make_request):
    team_id, lead = make_team()
    req = make_request(make_employee(team_id=team_id))

    assert client.patch(f"{APPROVALS}/{req.id}/reject", json={}, headers=lead_h(lead)).status_code == 400
    assert reject(client, req.id, lead_h(lead), reason="   ").status_code == 400

    r = reject(client, req.id, lead_h(lead), reason=" Release week ")
    assert r.status_code == 200
    assert r.json()["decision"] == "REJECTED"
    assert r.json()["rejectionReason"] == "Release week"
    db.expire_all()
    assert db.get(AbsenceRequest, req.id).status == AbsenceRequestStatus.REJECTED
    assert get_team_daily_capacity(db, team_id, MON, MON)[0]["absent_fte"] == Decimal("0.00")


def test_second_or_conflicting_decision_is_rejected(client, db, make_team, make_employee, make_request):
    team_id, lead = make_team()
    req = make_request(make_employee(team_id=team_id))
    assert approve(client, req.id, lead_h(lead)).status_code == 200

    for r in (approve(client, req.id, lead_h(lead)), reject(client, req.id, lead_h(lead))):
        assert r.status_code == 409
        assert r.json()["error"]["code"] == "INVALID_STATUS"
    assert db.query(AbsenceApproval).count() == 1


def test_cancelled_request_cannot_be_decided(client, make_team, make_employee, make_request):
    team_id, lead = make_team()
    req = make_request(make_employee(team_id=team_id), status=AbsenceRequestStatus.CANCELLED)
    assert approve(client, req.id, lead_h(lead)).json()["error"]["code"] == "INVALID_STATUS"


def test_only_the_right_approver_decides(client, hr, make_team, make_employee, make_request):
    team_id, lead = make_team()
    _, other_lead = make_team()
    member = make_employee(team_id=team_id)
    req = make_request(member)

    assert approve(client, req.id, lead_h(other_lead)).status_code == 403   # other team
    assert approve(client, req.id, headers("EMPLOYEE", member.id)).status_code == 403
    assert approve(client, req.id, hr).status_code == 403                    # the lead decides, not HR

    own = make_request(lead, start=date(2027, 5, 3), end=date(2027, 5, 3))
    r = approve(client, own.id, lead_h(lead))
    assert r.status_code == 403 and "own" in r.json()["error"]["message"]
    assert approve(client, own.id, hr).status_code == 200                    # HR decides the lead's request


# ---------- AP-04: substitute during review ----------

def test_approver_replaces_substitute_and_both_are_recorded(client, db, make_team, make_employee, make_request):
    team_id, lead = make_team()
    member = make_employee(team_id=team_id)
    old_sub = make_employee(team_id=team_id)
    new_sub = make_employee(team_id=team_id)
    req = make_request(member, substitute=old_sub)

    r = approve(client, req.id, lead_h(lead), {"substituteEmployeeId": new_sub.id})

    assert r.status_code == 200
    assert r.json()["previousSubstituteEmployeeId"] == old_sub.id
    assert r.json()["finalSubstituteEmployeeId"] == new_sub.id
    db.expire_all()
    assert db.get(AbsenceRequest, req.id).substitute_employee_id == new_sub.id


def test_invalid_substitute_is_refused(client, make_team, make_employee, make_request):
    team_id, lead = make_team()
    other_team_id, _ = make_team()
    member = make_employee(team_id=team_id)
    outsider = make_employee(team_id=other_team_id)
    absent = make_employee(team_id=team_id)
    make_request(absent, status=AbsenceRequestStatus.APPROVED)
    req = make_request(member)

    for sub_id in (outsider.id, absent.id, member.id):
        r = approve(client, req.id, lead_h(lead), {"substituteEmployeeId": sub_id})
        assert r.status_code == 400, sub_id
        assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_kept_substitute_who_is_absent_blocks_approval(client, make_team, make_employee, make_request):
    """Found in manual testing: the requested substitute is on approved leave in the same period."""
    team_id, lead = make_team()
    member = make_employee(team_id=team_id)
    on_leave = make_employee(team_id=team_id)
    make_request(on_leave, status=AbsenceRequestStatus.APPROVED)
    req = make_request(member, start=MON, end=MON, substitute=on_leave)

    assert client.get(f"{APPROVALS}/{req.id}", headers=lead_h(lead)).json()["substituteAvailable"] is False
    r = approve(client, req.id, lead_h(lead))
    assert r.status_code == 400
    assert "absent" in r.json()["error"]["message"]
    assert reject(client, req.id, lead_h(lead), reason="Substitute on leave").status_code == 200


def test_substitute_required_by_absence_type(client, db, make_team, make_employee, make_request):
    special = AbsenceType(code="TRAINING", name="Training", requires_substitute=True)
    db.add(special)
    db.commit()
    team_id, lead = make_team()
    member = make_employee(team_id=team_id)
    sub = make_employee(team_id=team_id)
    req = make_request(member, substitute=sub, type_id=special.id)

    r = approve(client, req.id, lead_h(lead), {"substituteEmployeeId": None})

    assert r.status_code == 400
    assert "substitute" in r.json()["error"]["message"]


def test_unknown_body_field_is_refused(client, make_team, make_employee, make_request):
    team_id, lead = make_team()
    req = make_request(make_employee(team_id=team_id))
    assert approve(client, req.id, lead_h(lead), {"status": "APPROVED"}).status_code == 400


# ---------- AP-05: history ----------

def test_history_by_role(client, hr, make_team, make_employee, make_request):
    team_id, lead = make_team()
    other_team_id, other_lead = make_team()
    member = make_employee(team_id=team_id)
    colleague = make_employee(team_id=team_id)
    stranger = make_employee(team_id=other_team_id)
    mine = make_request(member)
    theirs = make_request(stranger)
    assert reject(client, mine.id, lead_h(lead), reason="Release week").status_code == 200
    assert approve(client, theirs.id, lead_h(other_lead)).status_code == 200

    own = client.get(f"{APPROVALS}/history", headers=headers("EMPLOYEE", member.id)).json()
    assert [h["absenceRequestId"] for h in own] == [mine.id]
    assert own[0]["rejectionReason"] == "Release week"
    assert own[0]["approverName"] == f"{lead.first_name} {lead.last_name}"
    assert own[0]["status"] == "REJECTED"

    assert client.get(f"{APPROVALS}/history", headers=headers("EMPLOYEE", colleague.id)).json() == []
    assert [h["absenceRequestId"] for h in client.get(f"{APPROVALS}/history", headers=lead_h(lead)).json()] == [mine.id]
    assert len(client.get(f"{APPROVALS}/history", headers=hr).json()) == 2
    assert client.get(f"{APPROVALS}/history").status_code == 401


def test_decided_request_stays_visible_to_its_approver(client, make_team, make_employee, make_request):
    team_id, lead = make_team()
    req = make_request(make_employee(team_id=team_id))
    approve(client, req.id, lead_h(lead))

    r = client.get(f"{APPROVALS}/{req.id}", headers=lead_h(lead))

    assert r.status_code == 200
    assert r.json()["canDecide"] is False
    assert r.json()["decision"]["decision"] == ApprovalDecision.APPROVED.value


# ---------- AP-02: remaining entitlement and validation result ----------

def test_detail_shows_remaining_entitlement_and_validation(client, make_team, make_employee, make_request):
    team_id, lead = make_team()
    req = make_request(make_employee(team_id=team_id))

    d = client.get(f"{APPROVALS}/{req.id}", headers=lead_h(lead)).json()

    assert d["entitlement"]["deductsEntitlement"] is True
    period = d["entitlement"]["periods"][0]
    assert (period["leavePeriod"], period["workingDays"]) == (2027, 5)
    assert (float(period["remainingFteDays"]), float(period["remainingAfterApproval"])) == (30.0, 25.0)
    assert period["sufficient"] is True
    assert d["validation"] == {"valid": True, "code": None, "message": None}


def test_detail_warns_when_entitlement_is_not_enough(client, db, make_team, make_employee, make_request, vacation):
    team_id, lead = make_team()
    member = make_employee(team_id=team_id)
    req = make_request(member)
    db.query(AbsenceEntitlement).filter_by(employee_id=member.id).update({"allocated_amount": 3})
    db.commit()

    d = client.get(f"{APPROVALS}/{req.id}", headers=lead_h(lead)).json()

    assert d["entitlement"]["periods"][0]["sufficient"] is False
    assert d["validation"]["valid"] is False
    assert d["validation"]["code"] == "INSUFFICIENT_ENTITLEMENT"
    assert approve(client, req.id, lead_h(lead)).status_code == 400   # approval refuses it too


def test_detail_without_entitlement_record(client, db, make_team, make_employee, make_request):
    team_id, lead = make_team()
    member = make_employee(team_id=team_id)
    req = make_request(member)
    db.query(AbsenceEntitlement).delete()
    db.commit()

    d = client.get(f"{APPROVALS}/{req.id}", headers=lead_h(lead)).json()

    assert d["entitlement"]["periods"][0]["remainingFteDays"] is None
    assert d["entitlement"]["periods"][0]["sufficient"] is False
    assert d["validation"]["code"] == "NO_ENTITLEMENT"


def test_type_without_entitlement_shows_no_balance(client, db, make_team, make_employee, make_request):
    team_id, lead = make_team()
    special = AbsenceType(code="SPECIAL", name="Special leave", deducts_entitlement=False)
    db.add(special)
    db.commit()
    req = make_request(make_employee(team_id=team_id), type_id=special.id)

    d = client.get(f"{APPROVALS}/{req.id}", headers=lead_h(lead)).json()

    assert d["entitlement"] == {"deductsEntitlement": False, "periods": []}
    assert d["validation"]["valid"] is True


def test_decided_request_shows_current_balance_without_forecast(client, make_team, make_employee, make_request):
    team_id, lead = make_team()
    req = make_request(make_employee(team_id=team_id))
    approve(client, req.id, lead_h(lead))

    d = client.get(f"{APPROVALS}/{req.id}", headers=lead_h(lead)).json()

    period = d["entitlement"]["periods"][0]
    assert float(period["remainingFteDays"]) == 25.0
    assert period["remainingAfterApproval"] is None and period["sufficient"] is None
    assert d["validation"] is None


def test_capacity_preview_ignores_types_that_do_not_affect_capacity(client, db, make_team, make_employee, make_request):
    team_id, lead = make_team(min_fte=2)
    member = make_employee(team_id=team_id)
    remote = AbsenceType(code="REMOTE", name="Remote work", deducts_entitlement=False, affects_capacity=False)
    db.add(remote)
    db.commit()
    req = make_request(member, type_id=remote.id)

    day = client.get(f"{APPROVALS}/{req.id}", headers=lead_h(lead)).json()["capacity"][0]

    assert float(day["availableFte"]) == float(day["availableIfApprovedFte"]) == 2.0
    assert day["belowMinimumIfApproved"] is False


# ---------- AP-05: in-app notifications ----------

NOTIFICATIONS = "/api/v1/notifications"


def test_approval_and_rejection_notify_the_requester(client, make_team, make_employee, make_request):
    team_id, lead = make_team()
    member = make_employee(team_id=team_id)
    approved = make_request(member)
    rejected = make_request(member, start=date(2027, 3, 1), end=date(2027, 3, 2))

    assert approve(client, approved.id, lead_h(lead)).status_code == 200
    assert reject(client, rejected.id, lead_h(lead), reason="Release week").status_code == 200

    items = client.get(NOTIFICATIONS, headers=headers("EMPLOYEE", member.id)).json()
    assert [i["notificationType"] for i in items] == ["ABSENCE_REJECTED", "ABSENCE_APPROVED"]
    assert items[0]["message"] == "Your absence request for 01.03.2027 – 02.03.2027 was rejected."
    assert items[1]["message"] == "Your absence request for 04.01.2027 – 08.01.2027 was approved."
    assert items[0]["readAt"] is None


def test_notification_contains_no_private_details(client, make_team, make_employee, make_request):
    team_id, lead = make_team()
    member = make_employee(team_id=team_id)
    req = make_request(member)                       # comment "Family trip", type "Vacation"
    reject(client, req.id, lead_h(lead), reason="Confidential reason")

    text = client.get(NOTIFICATIONS, headers=headers("EMPLOYEE", member.id)).text

    for secret in ("Family trip", "Vacation", "Confidential reason"):
        assert secret not in text


def test_failed_decision_creates_no_notification(client, db, make_team, make_employee, make_request):
    team_id, lead = make_team()
    member = make_employee(team_id=team_id)
    req = make_request(member)
    assert approve(client, req.id, lead_h(lead)).status_code == 200

    assert approve(client, req.id, lead_h(lead)).status_code == 409      # second decision refused

    assert db.query(Notification).count() == 1


def test_notifications_are_private_and_can_be_marked_read(client, make_team, make_employee, make_request):
    team_id, lead = make_team()
    member = make_employee(team_id=team_id)
    colleague = make_employee(team_id=team_id)
    approve(client, make_request(member).id, lead_h(lead))
    mine = headers("EMPLOYEE", member.id)
    note = client.get(NOTIFICATIONS, headers=mine).json()[0]

    assert client.get(NOTIFICATIONS, headers=headers("EMPLOYEE", colleague.id)).json() == []
    assert client.patch(f"{NOTIFICATIONS}/{note['id']}/read", headers=headers("EMPLOYEE", colleague.id)).status_code == 404
    assert client.get(f"{NOTIFICATIONS}?unreadOnly=true", headers=mine).json() != []

    read = client.patch(f"{NOTIFICATIONS}/{note['id']}/read", headers=mine)

    assert read.status_code == 200 and read.json()["readAt"] is not None
    assert client.get(f"{NOTIFICATIONS}?unreadOnly=true", headers=mine).json() == []
    assert client.get(NOTIFICATIONS).status_code == 401
    assert client.patch(f"{NOTIFICATIONS}/999/read", headers=mine).status_code == 404
