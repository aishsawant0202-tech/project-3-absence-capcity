"""HR Admin gives the TEAM_LEAD role to an employee who has no team yet, so they can create one.

Only a TEAM_LEAD creates teams (team decision 19.11), and PATCH /api/v1/teams/{id}/lead only works
for an existing team. Without this, nobody could become a team creator through the app.

PATCH /api/v1/accounts/{id}   role -> TEAM_LEAD: active employee only (409 LEAD_NOT_ELIGIBLE)
                              TEAM_LEAD -> other role: only if they lead no team (409 TEAM_LEAD_REASSIGN_FIRST)
POST  /api/v1/accounts        may create a TEAM_LEAD account directly
"""

import pytest

from app.models import AccountStatus, EmployeeStatus, SystemRole, UserAccount
from tests.conftest import headers

ACCOUNTS = "/api/v1/accounts"
TEAMS = "/api/v1/teams"


@pytest.fixture
def make_account(db):
    def _make(employee, role=SystemRole.EMPLOYEE, status=AccountStatus.ACTIVE):
        account = UserAccount(
            employee_id=employee.id,
            username=f"user{employee.id}",
            password_hash="not-used-in-tests",
            system_role=role,
            status=status,
        )
        db.add(account)
        db.commit()
        db.refresh(account)
        return account

    return _make


@pytest.fixture
def hr(make_employee, make_account):
    admin = make_employee()
    make_account(admin, SystemRole.HR_ADMIN)
    return headers("HR_ADMIN", admin.id)


def set_role(client, account_id, role, hdrs):
    return client.patch(f"{ACCOUNTS}/{account_id}", json={"systemRole": role}, headers=hdrs)


def create_team(client, lead_id, name="Development"):
    return client.post(TEAMS, json={"name": name, "minRequiredFte": 2}, headers=headers("TEAM_LEAD", lead_id))


# ---------- promote to TEAM_LEAD ----------

def test_hr_promotes_employee_who_then_creates_a_team(client, hr, make_employee, make_account):
    emp = make_employee()
    account = make_account(emp)

    r = set_role(client, account.id, "TEAM_LEAD", hr)
    assert r.status_code == 200
    assert r.json()["systemRole"] == "TEAM_LEAD"

    r = create_team(client, emp.id)
    assert r.status_code == 201
    assert r.json()["teamLeadEmployeeId"] == emp.id


def test_promote_member_of_another_team(client, hr, make_employee, make_account):
    """A plain member can be promoted; creating their own team moves them out of the old one."""
    lead = make_employee()
    make_account(lead, SystemRole.TEAM_LEAD)
    old_team = create_team(client, lead.id, "Old").json()
    emp = make_employee(team_id=old_team["id"])
    account = make_account(emp)

    assert set_role(client, account.id, "TEAM_LEAD", hr).status_code == 200
    r = create_team(client, emp.id, "New")
    assert r.status_code == 201


def test_cannot_promote_inactive_employee(client, hr, make_employee, make_account):
    emp = make_employee(status=EmployeeStatus.INACTIVE)
    account = make_account(emp, status=AccountStatus.INACTIVE)

    r = set_role(client, account.id, "TEAM_LEAD", hr)

    assert r.status_code == 409
    assert r.json()["error"]["code"] == "LEAD_NOT_ELIGIBLE"


def test_hr_creates_team_lead_account_directly(client, hr, make_employee):
    emp = make_employee()

    r = client.post(
        ACCOUNTS,
        json={"employeeId": emp.id, "username": "newlead", "password": "Secret123!", "systemRole": "TEAM_LEAD"},
        headers=hr,
    )

    assert r.status_code == 201
    assert r.json()["systemRole"] == "TEAM_LEAD"


def test_only_hr_changes_roles(client, make_employee, make_account):
    emp = make_employee()
    account = make_account(emp)
    lead = make_employee()
    make_account(lead, SystemRole.TEAM_LEAD)

    r = set_role(client, account.id, "TEAM_LEAD", headers("TEAM_LEAD", lead.id))

    assert r.status_code == 403


# ---------- demote a TEAM_LEAD ----------

def test_cannot_demote_lead_of_a_team(client, hr, make_employee, make_account):
    lead = make_employee()
    account = make_account(lead, SystemRole.TEAM_LEAD)
    assert create_team(client, lead.id).status_code == 201

    r = set_role(client, account.id, "EMPLOYEE", hr)

    assert r.status_code == 409
    assert r.json()["error"]["code"] == "TEAM_LEAD_REASSIGN_FIRST"


def test_can_demote_lead_without_a_team(client, hr, make_employee, make_account):
    """E.g. HR promoted the wrong person, who has not created a team yet."""
    emp = make_employee()
    account = make_account(emp, SystemRole.TEAM_LEAD)

    r = set_role(client, account.id, "EMPLOYEE", hr)

    assert r.status_code == 200
    assert r.json()["systemRole"] == "EMPLOYEE"


def test_released_lead_can_be_promoted_again(client, db, hr, make_employee, make_account):
    """Lead replaced by HR -> role EMPLOYEE; HR promotes them again -> they create a new team."""
    old_lead = make_employee()
    old_account = make_account(old_lead, SystemRole.TEAM_LEAD)
    team = create_team(client, old_lead.id).json()
    new_lead = make_employee()
    make_account(new_lead)
    r = client.patch(f"{TEAMS}/{team['id']}/lead", json={"teamLeadEmployeeId": new_lead.id}, headers=hr)
    assert r.status_code == 200
    db.expire_all()
    assert db.get(UserAccount, old_account.id).system_role == SystemRole.EMPLOYEE

    assert set_role(client, old_account.id, "TEAM_LEAD", hr).status_code == 200
    assert create_team(client, old_lead.id, "Second team").status_code == 201
