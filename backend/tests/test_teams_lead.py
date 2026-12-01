"""M1-01 – M1-03 / M1-D01: team lead reassignment and the rules that keep every active team led.

TM-06  PATCH /api/v1/teams/{id}/lead            (HR Admin assigns / replaces a lead)
TM-07  PATCH /api/v1/employees/{id}             (a lead cannot be moved to another team)
TM-08  PATCH /api/v1/employees/{id}/status      (a lead cannot be deactivated – option A)
       PATCH /api/v1/teams/{id}/status          (HR Admin closes a team only when the lead is the last active
                                                 member, which releases the lead; reopening needs an active lead)
"""

from decimal import Decimal

import pytest

from app.models import AccountStatus, EmployeeStatus, SystemRole, Team, TeamStatus, UserAccount
from tests.conftest import headers

TEAMS = "/api/v1/teams"
EMPLOYEES = "/api/v1/employees"


@pytest.fixture
def make_account(db):
    """Give an employee a user account with this role and status."""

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
        return account

    return _make


@pytest.fixture
def hr(make_employee, make_account):
    admin = make_employee()
    make_account(admin, SystemRole.HR_ADMIN)
    return headers("HR_ADMIN", admin.id)


@pytest.fixture
def team_with_lead(client, make_employee, make_account):
    """A team created through the API by a Team Lead (who has an account); returns (team JSON, lead)."""

    def _make(name="Development"):
        lead = make_employee()
        make_account(lead, SystemRole.TEAM_LEAD)
        r = client.post(TEAMS, json={"name": name, "minRequiredFte": 2}, headers=headers("TEAM_LEAD", lead.id))
        assert r.status_code == 201
        return r.json(), lead

    return _make


def role_of(db, employee) -> SystemRole:
    db.expire_all()
    return db.query(UserAccount).filter_by(employee_id=employee.id).one().system_role


def assign(client, team_id, employee_id, hdrs):
    return client.patch(f"{TEAMS}/{team_id}/lead", json={"teamLeadEmployeeId": employee_id}, headers=hdrs)


def set_status(client, team_id, status, hdrs):
    return client.patch(f"{TEAMS}/{team_id}/status", json={"status": status}, headers=hdrs)


def close(client, team_id, hdrs):
    return set_status(client, team_id, "INACTIVE", hdrs)


# ---------- TM-06: assign / replace a lead – success ----------

def test_hr_replaces_lead(client, db, hr, team_with_lead, make_employee, make_account):
    team, old_lead = team_with_lead()
    other_team, _ = team_with_lead("Marketing")
    new_lead = make_employee(team_id=other_team["id"])  # member of another team -> moved automatically
    make_account(new_lead)

    r = assign(client, team["id"], new_lead.id, hr)

    assert r.status_code == 200
    assert r.json()["teamLeadEmployeeId"] == new_lead.id
    db.expire_all()
    assert new_lead.team_id == team["id"]                 # moved into the team
    assert role_of(db, new_lead) == SystemRole.TEAM_LEAD
    assert old_lead.team_id == team["id"]                 # old lead stays a member ...
    assert old_lead.status == EmployeeStatus.ACTIVE       # ... and stays active
    assert role_of(db, old_lead) == SystemRole.EMPLOYEE


def test_new_lead_without_team_is_moved_in(client, db, hr, team_with_lead, make_employee, make_account):
    team, _ = team_with_lead()
    new_lead = make_employee(team_id=None)
    make_account(new_lead)

    assert assign(client, team["id"], new_lead.id, hr).status_code == 200
    db.expire_all()
    assert new_lead.team_id == team["id"]


def test_team_without_lead_gets_one(client, db, hr, make_employee, make_account):
    team = Team(name="Old data", min_required_fte=Decimal("1"), status=TeamStatus.ACTIVE)
    db.add(team)
    db.commit()
    new_lead = make_employee()
    make_account(new_lead)

    r = assign(client, team.id, new_lead.id, hr)

    assert r.status_code == 200
    assert r.json()["teamLeadEmployeeId"] == new_lead.id


def test_inactive_team_gets_a_lead(client, db, hr, team_with_lead, make_employee, make_account):
    team, _ = team_with_lead()
    assert close(client, team["id"], hr).status_code == 200   # lead released
    new_lead = make_employee()
    make_account(new_lead)

    r = assign(client, team["id"], new_lead.id, hr)

    assert r.status_code == 200
    assert r.json()["status"] == "INACTIVE"
    db.expire_all()
    assert new_lead.team_id == team["id"]


def test_old_lead_can_lead_another_team_later(client, db, hr, team_with_lead, make_employee, make_account):
    team, old_lead = team_with_lead()
    new_lead = make_employee()
    make_account(new_lead)
    assign(client, team["id"], new_lead.id, hr)
    second = Team(name="Second", min_required_fte=Decimal("1"), status=TeamStatus.ACTIVE)
    db.add(second)
    db.commit()

    assert assign(client, second.id, old_lead.id, hr).status_code == 200
    assert role_of(db, old_lead) == SystemRole.TEAM_LEAD


# ---------- TM-06: rejected ----------

@pytest.mark.parametrize("role", ["TEAM_LEAD", "EMPLOYEE"])
def test_only_hr_can_assign(client, team_with_lead, make_employee, make_account, role):
    team, lead = team_with_lead()
    candidate = make_employee()
    make_account(candidate)

    r = assign(client, team["id"], candidate.id, headers(role, lead.id))

    assert r.status_code == 403


def test_unknown_team_404(client, hr, make_employee):
    assert assign(client, 9999, make_employee().id, hr).status_code == 404


def test_unknown_employee_404(client, hr, team_with_lead):
    team, _ = team_with_lead()
    assert assign(client, team["id"], 9999, hr).status_code == 404


@pytest.mark.parametrize("body", [{}, {"teamLeadEmployeeId": None}, {"teamLeadEmployeeId": 1, "extra": 1}])
def test_body_must_name_a_lead(client, hr, team_with_lead, body):
    team, _ = team_with_lead()
    r = client.patch(f"{TEAMS}/{team['id']}/lead", json=body, headers=hr)
    assert r.status_code == 400


def test_inactive_employee_not_eligible(client, hr, team_with_lead, make_employee, make_account):
    team, _ = team_with_lead()
    candidate = make_employee(status=EmployeeStatus.INACTIVE)
    make_account(candidate)

    r = assign(client, team["id"], candidate.id, hr)

    assert r.status_code == 409
    assert r.json()["error"]["code"] == "LEAD_NOT_ELIGIBLE"


def test_employee_without_account_not_eligible(client, hr, team_with_lead, make_employee):
    team, _ = team_with_lead()

    r = assign(client, team["id"], make_employee().id, hr)

    assert r.status_code == 409
    assert r.json()["error"]["code"] == "LEAD_NOT_ELIGIBLE"


def test_inactive_account_not_eligible(client, hr, team_with_lead, make_employee, make_account):
    team, _ = team_with_lead()
    candidate = make_employee()
    make_account(candidate, status=AccountStatus.INACTIVE)

    assert assign(client, team["id"], candidate.id, hr).json()["error"]["code"] == "LEAD_NOT_ELIGIBLE"


def test_hr_admin_not_eligible(client, hr, team_with_lead, make_employee, make_account):
    team, _ = team_with_lead()
    other_admin = make_employee()
    make_account(other_admin, SystemRole.HR_ADMIN)

    assert assign(client, team["id"], other_admin.id, hr).json()["error"]["code"] == "LEAD_NOT_ELIGIBLE"


def test_lead_of_another_team_rejected(client, db, hr, team_with_lead):
    team, lead = team_with_lead()
    _, other_lead = team_with_lead("Marketing")

    r = assign(client, team["id"], other_lead.id, hr)

    assert r.status_code == 409
    assert r.json()["error"]["code"] == "ALREADY_TEAM_LEAD"
    db.expire_all()
    assert db.get(Team, team["id"]).team_lead_employee_id == lead.id  # nothing changed


def test_current_lead_again_rejected(client, hr, team_with_lead):
    team, lead = team_with_lead()
    assert assign(client, team["id"], lead.id, hr).json()["error"]["code"] == "ALREADY_TEAM_LEAD"


# ---------- TM-07: a lead cannot be moved to another team (M1-02) ----------

def test_lead_cannot_be_moved(client, db, hr, team_with_lead):
    team, lead = team_with_lead()
    other, _ = team_with_lead("Marketing")

    r = client.patch(f"{EMPLOYEES}/{lead.id}", json={"teamId": other["id"]}, headers=hr)

    assert r.status_code == 409
    assert r.json()["error"]["code"] == "TEAM_LEAD_REASSIGN_FIRST"
    db.expire_all()
    assert lead.team_id == team["id"]


def test_lead_cannot_be_removed_from_team(client, hr, team_with_lead):
    _, lead = team_with_lead()
    r = client.patch(f"{EMPLOYEES}/{lead.id}", json={"teamId": None}, headers=hr)
    assert r.json()["error"]["code"] == "TEAM_LEAD_REASSIGN_FIRST"


def test_lead_can_be_edited_without_team_change(client, hr, team_with_lead):
    team, lead = team_with_lead()
    r = client.patch(f"{EMPLOYEES}/{lead.id}", json={"jobTitle": "Head of Dev", "teamId": team["id"]}, headers=hr)
    assert r.status_code == 200


def test_member_can_still_be_moved(client, hr, team_with_lead, make_employee):
    team, _ = team_with_lead()
    other, _ = team_with_lead("Marketing")
    member = make_employee(team_id=team["id"])

    r = client.patch(f"{EMPLOYEES}/{member.id}", json={"teamId": other["id"]}, headers=hr)

    assert r.status_code == 200


def test_old_lead_can_be_moved_after_reassignment(client, hr, team_with_lead, make_employee, make_account):
    team, old_lead = team_with_lead()
    other, _ = team_with_lead("Marketing")
    new_lead = make_employee()
    make_account(new_lead)
    assign(client, team["id"], new_lead.id, hr)

    r = client.patch(f"{EMPLOYEES}/{old_lead.id}", json={"teamId": other["id"]}, headers=hr)

    assert r.status_code == 200


# ---------- TM-08: a lead cannot be deactivated (M1-D01 option A) ----------

def test_lead_cannot_be_deactivated(client, db, hr, team_with_lead):
    _, lead = team_with_lead()

    r = client.patch(f"{EMPLOYEES}/{lead.id}/status", json={"status": "INACTIVE"}, headers=hr)

    assert r.status_code == 409
    assert r.json()["error"]["code"] == "TEAM_LEAD_REASSIGN_FIRST"
    db.expire_all()
    assert lead.status == EmployeeStatus.ACTIVE


def test_member_can_be_deactivated(client, hr, team_with_lead, make_employee):
    team, _ = team_with_lead()
    member = make_employee(team_id=team["id"])
    r = client.patch(f"{EMPLOYEES}/{member.id}/status", json={"status": "INACTIVE"}, headers=hr)
    assert r.status_code == 200


def test_old_lead_can_be_deactivated_after_reassignment(client, hr, team_with_lead, make_employee, make_account):
    team, old_lead = team_with_lead()
    new_lead = make_employee()
    make_account(new_lead)
    assign(client, team["id"], new_lead.id, hr)

    r = client.patch(f"{EMPLOYEES}/{old_lead.id}/status", json={"status": "INACTIVE"}, headers=hr)

    assert r.status_code == 200
    assert r.json()["status"] == "INACTIVE"


# ---------- TM-08: HR Admin closes a team ----------

def test_hr_closes_team_and_releases_lead(client, db, hr, team_with_lead):
    team, lead = team_with_lead()

    r = close(client, team["id"], hr)

    assert r.status_code == 200
    assert r.json() == {**team, "status": "INACTIVE", "teamLeadEmployeeId": None}
    db.expire_all()
    assert db.get(Team, team["id"]) is not None          # never deleted
    assert role_of(db, lead) == SystemRole.EMPLOYEE       # no longer a lead ...
    assert lead.status == EmployeeStatus.ACTIVE           # ... still employed ...
    assert lead.team_id == team["id"]                     # ... and still in the closed team until HR moves them


def test_close_blocked_while_active_members_left(client, db, hr, team_with_lead, make_employee):
    team, lead = team_with_lead()
    make_employee(team_id=team["id"])
    make_employee(team_id=team["id"])

    r = close(client, team["id"], hr)

    assert r.status_code == 409
    assert r.json()["error"]["code"] == "TEAM_HAS_ACTIVE_MEMBERS"
    assert "2 active members" in r.json()["error"]["message"]
    db.expire_all()
    assert db.get(Team, team["id"]).status == TeamStatus.ACTIVE   # nothing changed
    assert db.get(Team, team["id"]).team_lead_employee_id == lead.id
    assert role_of(db, lead) == SystemRole.TEAM_LEAD


def test_inactive_members_do_not_block_closing(client, hr, team_with_lead, make_employee):
    team, _ = team_with_lead()
    make_employee(team_id=team["id"], status=EmployeeStatus.INACTIVE)   # left the company: history only

    assert close(client, team["id"], hr).status_code == 200


def test_close_after_members_moved(client, hr, team_with_lead, make_employee):
    team, _ = team_with_lead("Marketing")
    sales, _ = team_with_lead("Sales")
    member = make_employee(team_id=team["id"])
    assert close(client, team["id"], hr).status_code == 409

    client.patch(f"{EMPLOYEES}/{member.id}", json={"teamId": sales["id"]}, headers=hr)  # merge into Sales

    assert close(client, team["id"], hr).status_code == 200


def test_released_lead_can_be_moved_and_lead_again(client, db, hr, team_with_lead):
    team, lead = team_with_lead("Marketing")
    sales, _ = team_with_lead("Sales")
    close(client, team["id"], hr)

    moved = client.patch(f"{EMPLOYEES}/{lead.id}", json={"teamId": sales["id"]}, headers=hr)
    third = Team(name="Third", min_required_fte=Decimal("1"), status=TeamStatus.ACTIVE)
    db.add(third)
    db.commit()

    assert moved.status_code == 200                          # M1-02 no longer blocks: they lead nothing
    assert assign(client, third.id, lead.id, hr).status_code == 200
    assert role_of(db, lead) == SystemRole.TEAM_LEAD


def test_released_lead_can_be_deactivated(client, hr, team_with_lead):
    team, lead = team_with_lead()
    close(client, team["id"], hr)

    r = client.patch(f"{EMPLOYEES}/{lead.id}/status", json={"status": "INACTIVE"}, headers=hr)

    assert r.status_code == 200


def test_closing_a_closed_team_changes_nothing(client, hr, team_with_lead):
    team, _ = team_with_lead()
    close(client, team["id"], hr)

    r = close(client, team["id"], hr)

    assert r.status_code == 200
    assert r.json()["status"] == "INACTIVE"


# ---------- TM-08: HR Admin reopens a team – needs an active lead (M1-03) ----------

def test_reopen_needs_a_lead_first(client, db, hr, team_with_lead, make_employee, make_account):
    team, _ = team_with_lead()
    close(client, team["id"], hr)

    no_lead = set_status(client, team["id"], "ACTIVE", hr)
    new_lead = make_employee()
    make_account(new_lead)
    assign(client, team["id"], new_lead.id, hr)
    reopened = set_status(client, team["id"], "ACTIVE", hr)

    assert no_lead.status_code == 409
    assert no_lead.json()["error"]["code"] == "TEAM_HAS_NO_ACTIVE_LEAD"
    assert reopened.status_code == 200
    assert reopened.json()["status"] == "ACTIVE"
    assert reopened.json()["teamLeadEmployeeId"] == new_lead.id


def _inactive_team(db, lead_id=None):
    team = Team(name="Sleeping", min_required_fte=Decimal("1"), status=TeamStatus.INACTIVE, team_lead_employee_id=lead_id)
    db.add(team)
    db.commit()
    return team


def test_reopen_team_with_inactive_lead_rejected(client, db, hr, make_employee):
    lead = make_employee(status=EmployeeStatus.INACTIVE)  # old data: lead already inactive
    team = _inactive_team(db, lead.id)

    r = set_status(client, team.id, "ACTIVE", hr)

    assert r.status_code == 409
    assert r.json()["error"]["code"] == "TEAM_HAS_NO_ACTIVE_LEAD"


# ---------- TM-08: team status – validation and access ----------

@pytest.mark.parametrize("body", [{"status": "DELETED"}, {"status": "inactive"}, {}, {"status": None}, {"status": "INACTIVE", "x": 1}])
def test_invalid_status_body_returns_400(client, hr, team_with_lead, body):
    team, _ = team_with_lead()

    r = client.patch(f"{TEAMS}/{team['id']}/status", json=body, headers=hr)

    assert r.status_code == 400
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("role", ["TEAM_LEAD", "EMPLOYEE"])
def test_only_hr_changes_team_status(client, db, team_with_lead, role):
    team, lead = team_with_lead()

    r = close(client, team["id"], headers(role, lead.id))   # even the team's own lead

    assert r.status_code == 403
    assert r.json()["error"]["code"] == "FORBIDDEN"
    db.expire_all()
    assert db.get(Team, team["id"]).status == TeamStatus.ACTIVE


def test_status_of_unknown_team_404(client, hr):
    assert close(client, 9999, hr).status_code == 404


def test_status_without_login_401(client, team_with_lead):
    team, _ = team_with_lead()
    assert client.patch(f"{TEAMS}/{team['id']}/status", json={"status": "INACTIVE"}).status_code == 401
