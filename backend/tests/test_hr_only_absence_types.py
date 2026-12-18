"""Absence types approved by HR Admin (Member 2, US-E08).

Special leave: the employee requests it, and the request goes to HR Admin instead of
the Team Lead. All other leave still goes to the Team Lead. HR Admin can also grant
special leave directly with /api/v1/special-leaves.
"""

from datetime import date

import pytest

from app.models import AbsenceRequest, AbsenceRequestStatus, AbsenceType, SystemRole, UserAccount
from tests.conftest import headers

TEAMS = "/api/v1/teams"
APPROVALS = "/api/v1/approvals"


@pytest.fixture
def types(db):
    vacation = AbsenceType(code="VACATION", name="Annual leave", deducts_entitlement=False)
    special = AbsenceType(code="SPECIAL", name="Special leave", deducts_entitlement=False, hr_only=True)
    db.add_all([vacation, special])
    db.commit()
    return vacation, special


@pytest.fixture
def team(client, db, make_employee):
    """A team with a lead and one member. Returns (lead, member)."""
    lead = make_employee()
    db.add(UserAccount(employee_id=lead.id, username=f"lead{lead.id}", password_hash="x",
                       system_role=SystemRole.TEAM_LEAD))
    db.commit()
    r = client.post(TEAMS, json={"name": "Dev", "minRequiredFte": 1}, headers=headers("TEAM_LEAD", lead.id))
    assert r.status_code == 201
    member = make_employee(team_id=r.json()["id"])
    return lead, member


def pending_request(db, employee, absence_type):
    r = AbsenceRequest(employee_id=employee.id, absence_type_id=absence_type.id,
                       start_date=date(2027, 2, 1), end_date=date(2027, 2, 2),
                       status=AbsenceRequestStatus.PENDING)
    db.add(r)
    db.commit()
    db.refresh(r)
    return r


def pending_ids(client, hdrs):
    r = client.get(f"{APPROVALS}/pending", headers=hdrs)
    assert r.status_code == 200
    return [item["id"] for item in r.json()]


def test_employee_can_request_special_leave(client, make_employee, types):
    emp = make_employee()
    _, special = types

    listed = client.get("/api/v1/absences/types", headers=headers("EMPLOYEE", emp.id)).json()
    r = client.post(
        "/api/v1/absences",
        json={"absenceTypeId": special.id, "startDate": "2027-02-01", "endDate": "2027-02-02"},
        headers=headers("EMPLOYEE", emp.id),
    )

    assert "SPECIAL" in [t["code"] for t in listed]
    assert r.status_code == 201
    assert r.json()["status"] == "PENDING"


def test_special_leave_goes_to_hr_not_to_the_team_lead(client, db, make_employee, types, team):
    vacation, special = types
    lead, member = team
    hr = headers("HR_ADMIN", make_employee().id)
    normal = pending_request(db, member, vacation)
    special_req = pending_request(db, member, special)

    assert pending_ids(client, headers("TEAM_LEAD", lead.id)) == [normal.id]
    assert special_req.id in pending_ids(client, hr)
    assert normal.id not in pending_ids(client, hr)


def test_team_lead_cannot_approve_special_leave_but_hr_can(client, db, make_employee, types, team):
    _, special = types
    lead, member = team
    request = pending_request(db, member, special)

    by_lead = client.patch(f"{APPROVALS}/{request.id}/approve", json={}, headers=headers("TEAM_LEAD", lead.id))
    by_hr = client.patch(f"{APPROVALS}/{request.id}/approve", json={}, headers=headers("HR_ADMIN", make_employee().id))

    assert by_lead.status_code == 403
    assert by_hr.status_code == 200


def test_hr_can_still_grant_special_leave_directly(client, make_employee, types):
    emp = make_employee()
    _, special = types

    r = client.post(
        "/api/v1/special-leaves",
        json={"employeeId": emp.id, "absenceTypeId": special.id, "startDate": "2027-02-01",
              "endDate": "2027-02-02", "reason": "Wedding"},
        headers=headers("HR_ADMIN", make_employee().id),
    )

    assert r.status_code == 201
    assert r.json()["status"] == "APPROVED"


def test_hr_admin_sees_and_sets_the_flag(client, make_employee, types):
    hr = headers("HR_ADMIN", make_employee().id)
    vacation, _ = types

    all_types = client.get("/api/v1/absence-types/all", headers=hr).json()
    assert {t["code"]: t["hrOnly"] for t in all_types} == {"VACATION": False, "SPECIAL": True}

    r = client.put(f"/api/v1/absence-types/{vacation.id}", json={"hrOnly": True}, headers=hr)
    assert r.status_code == 200
    assert r.json()["hrOnly"] is True


def test_employee_does_not_need_a_substitute(client, db, make_employee):
    t = AbsenceType(code="UNPAID", name="Unpaid leave", deducts_entitlement=False, requires_substitute=True)
    db.add(t)
    db.commit()
    emp = make_employee()

    r = client.post(
        "/api/v1/absences",
        json={"absenceTypeId": t.id, "startDate": "2027-02-01", "endDate": "2027-02-02"},
        headers=headers("EMPLOYEE", emp.id),
    )

    assert r.status_code == 201
    assert r.json()["substituteEmployeeId"] is None
