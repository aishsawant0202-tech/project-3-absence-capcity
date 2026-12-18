"""Tests for carry-over (Member 2, US-E05).

Manual carry-over for one entitlement, the year-end job for all employees and the
expiry of unused carried-over days after 31 March (German law, BUrlG section 7).
"""

from datetime import date
from decimal import Decimal

import pytest

from app.dependencies import CurrentUser
from app.errors import ApiError
from app.models import AbsenceEntitlement, AbsenceType, SystemRole
from app.models.user_account import UserAccount
from app.services import entitlement_history_service as service
from app.services import year_end_job
from tests.conftest import headers

ENT = "/api/v1/entitlements"


@pytest.fixture
def vacation(db):
    t = AbsenceType(code="VACATION", name="Vacation", deducts_entitlement=True)
    db.add(t)
    db.commit()
    return t


@pytest.fixture
def hr(make_employee):
    return headers("HR_ADMIN", make_employee().id)


def entitlement(db, employee, absence_type, year, allocated, used=0, carried=0):
    e = AbsenceEntitlement(
        employee_id=employee.id,
        absence_type_id=absence_type.id,
        leave_period=year,
        allocated_amount=Decimal(allocated),
        used_amount=Decimal(used),
        carried_over_amount=Decimal(carried),
    )
    db.add(e)
    db.commit()
    db.refresh(e)
    return e


def history(client, hr, entitlement_id):
    return client.get(f"{ENT}/{entitlement_id}/history", headers=hr).json()


# ===================== Manual carry-over (one entitlement) =====================

def test_manual_carry_over_moves_days_and_reduces_old_year(client, db, hr, make_employee, vacation):
    emp = make_employee()
    old = entitlement(db, emp, vacation, 2026, 24, used=19)
    new = entitlement(db, emp, vacation, 2027, 30)

    r = client.post(f"{ENT}/{old.id}/carry-over", json={"amount": 3}, headers=hr)

    assert r.status_code == 200
    assert r.json()["leavePeriod"] == 2027
    assert r.json()["carriedOverAmount"] == 3
    assert r.json()["remainingAmount"] == 33
    db.refresh(old)
    assert old.allocated_amount + old.carried_over_amount - old.used_amount == 2
    assert history(client, hr, new.id)[0]["changeType"] == "CARRY_OVER"
    assert history(client, hr, old.id)[0]["changeType"] == "CARRY_OVER"


def test_manual_carry_over_without_amount_moves_everything(client, db, hr, make_employee, vacation):
    emp = make_employee()
    old = entitlement(db, emp, vacation, 2026, 24, used=20)
    entitlement(db, emp, vacation, 2027, 30)

    r = client.post(f"{ENT}/{old.id}/carry-over", json={}, headers=hr)

    assert r.status_code == 200
    assert r.json()["carriedOverAmount"] == 4


def test_manual_carry_over_without_amount_moves_at_most_5(client, db, hr, make_employee, vacation):
    emp = make_employee()
    old = entitlement(db, emp, vacation, 2026, 24, used=4)  # 20 left
    entitlement(db, emp, vacation, 2027, 30)

    r = client.post(f"{ENT}/{old.id}/carry-over", json={}, headers=hr)

    assert r.status_code == 200
    assert r.json()["carriedOverAmount"] == 5


def test_manual_carry_over_more_than_5_is_refused(client, db, hr, make_employee, vacation):
    emp = make_employee()
    old = entitlement(db, emp, vacation, 2026, 24, used=4)  # 20 left
    entitlement(db, emp, vacation, 2027, 30)

    r = client.post(f"{ENT}/{old.id}/carry-over", json={"amount": 6}, headers=hr)

    assert r.status_code == 400
    assert "At most 5" in r.json()["error"]["message"]


@pytest.mark.parametrize(
    "used, create_next, body, status, code",
    [
        (24, True, {}, 400, "VALIDATION_ERROR"),             # nothing left
        (19, True, {"amount": 6}, 400, "VALIDATION_ERROR"),  # more than left
        (19, False, {}, 400, "NO_TARGET_ENTITLEMENT"),       # 2027 missing
        (19, True, {"amount": 0}, 400, "VALIDATION_ERROR"),  # amount must be above 0
    ],
)
def test_manual_carry_over_errors(client, db, hr, make_employee, vacation, used, create_next, body, status, code):
    emp = make_employee()
    old = entitlement(db, emp, vacation, 2026, 24, used=used)
    if create_next:
        entitlement(db, emp, vacation, 2027, 30)

    r = client.post(f"{ENT}/{old.id}/carry-over", json=body, headers=hr)

    assert r.status_code == status
    assert r.json()["error"]["code"] == code


def test_manual_carry_over_only_once(client, db, hr, make_employee, vacation):
    emp = make_employee()
    old = entitlement(db, emp, vacation, 2026, 24, used=10)
    entitlement(db, emp, vacation, 2027, 30)
    client.post(f"{ENT}/{old.id}/carry-over", json={"amount": 2}, headers=hr)

    r = client.post(f"{ENT}/{old.id}/carry-over", json={"amount": 2}, headers=hr)

    assert r.status_code == 409
    assert r.json()["error"]["code"] == "CARRY_OVER_EXISTS"


def test_manual_carry_over_is_hr_only(client, db, make_employee, vacation):
    emp = make_employee()
    old = entitlement(db, emp, vacation, 2026, 24)

    r = client.post(f"{ENT}/{old.id}/carry-over", json={}, headers=headers("EMPLOYEE", emp.id))

    assert r.status_code == 403


# ===================== Year-end job for all employees =====================

def test_year_end_carries_over_for_everybody(client, db, hr, make_employee, vacation):
    ben, cara, dina = make_employee(), make_employee(), make_employee()
    ben_old = entitlement(db, ben, vacation, 2026, 24, used=19)    # 5 left
    ben_new = entitlement(db, ben, vacation, 2027, 30)
    cara_old = entitlement(db, cara, vacation, 2026, 24, used=24)  # nothing left
    entitlement(db, cara, vacation, 2027, 30)
    dina_old = entitlement(db, dina, vacation, 2026, 15, used=11)  # 4 left, no 2027 yet

    r = client.post(f"{ENT}/carry-over/run", json={"year": 2026}, headers=hr)

    assert r.status_code == 200
    report = r.json()
    assert report["done"] == 2
    assert report["skipped"] == 1
    by_id = {i["entitlementId"]: i for i in report["items"]}
    assert by_id[ben_old.id]["status"] == "CARRIED"
    assert by_id[ben_old.id]["days"] == 5
    assert by_id[cara_old.id]["status"] == "SKIPPED"
    assert by_id[dina_old.id]["status"] == "CARRIED"
    db.refresh(ben_new)
    assert ben_new.carried_over_amount == 5


def test_year_end_creates_missing_next_year_entitlement(client, db, hr, make_employee, vacation):
    emp = make_employee()
    entitlement(db, emp, vacation, 2026, 15, used=11)  # 4 left, no 2027

    client.post(f"{ENT}/carry-over/run", json={"year": 2026}, headers=hr)

    new = db.query(AbsenceEntitlement).filter_by(employee_id=emp.id, leave_period=2027).one()
    assert new.allocated_amount == 15   # same allocation as last year
    assert new.carried_over_amount == 4


def test_year_end_carries_at_most_5_and_rest_expires(client, db, hr, make_employee, vacation):
    emp = make_employee()
    old = entitlement(db, emp, vacation, 2026, 20)  # nothing used, 20 left
    new = entitlement(db, emp, vacation, 2027, 20)

    r = client.post(f"{ENT}/carry-over/run", json={"year": 2026}, headers=hr)

    item = r.json()["items"][0]
    assert item["status"] == "CARRIED"
    assert item["days"] == 5
    assert "15" in item["reason"]
    db.refresh(old)
    db.refresh(new)
    assert new.carried_over_amount == 5
    assert old.allocated_amount + old.carried_over_amount - old.used_amount == 0
    assert [h["changeType"] for h in history(client, hr, old.id)] == ["EXPIRY", "CARRY_OVER"]


def test_year_end_run_twice_changes_nothing(client, db, hr, make_employee, vacation):
    emp = make_employee()
    entitlement(db, emp, vacation, 2026, 24, used=19)
    new = entitlement(db, emp, vacation, 2027, 30)
    client.post(f"{ENT}/carry-over/run", json={"year": 2026}, headers=hr)

    r = client.post(f"{ENT}/carry-over/run", json={"year": 2026}, headers=hr)

    assert r.json()["done"] == 0
    db.refresh(new)
    assert new.carried_over_amount == 5


def test_year_end_is_hr_only(client, make_employee):
    emp = make_employee()
    r = client.post(f"{ENT}/carry-over/run", json={"year": 2026}, headers=headers("TEAM_LEAD", emp.id))
    assert r.status_code == 403


# ===================== Expiry after 31 March =====================

def test_expire_before_31_march_is_refused(client, hr):
    # 31.03.2099 is always in the future
    r = client.post(f"{ENT}/carry-over/expire", json={"year": 2099}, headers=hr)

    assert r.status_code == 400
    assert r.json()["error"]["code"] == "TOO_EARLY"


def test_expire_removes_only_unused_carried_days(db, make_employee, vacation):
    hr_user = CurrentUser(role=SystemRole.HR_ADMIN, employee_id=make_employee().id)
    ben, cara = make_employee(), make_employee()
    ben_e = entitlement(db, ben, vacation, 2027, 30, carried=5, used=2)    # 3 carried days unused
    cara_e = entitlement(db, cara, vacation, 2027, 30, carried=5, used=8)  # all carried days used

    report = service.run_carry_over_expiry(db, hr_user, 2027, today=date(2027, 4, 1))

    assert report.done == 1
    db.refresh(ben_e)
    db.refresh(cara_e)
    assert ben_e.carried_over_amount == 2
    assert cara_e.carried_over_amount == 5
    assert service.list_history(db, hr_user, ben_e.id)[0].change_type == "EXPIRY"


def test_expire_on_31_march_is_still_too_early(db, make_employee):
    hr_user = CurrentUser(role=SystemRole.HR_ADMIN, employee_id=make_employee().id)
    with pytest.raises(ApiError) as err:
        service.run_carry_over_expiry(db, hr_user, 2027, today=date(2027, 3, 31))
    assert err.value.code == "TOO_EARLY"



# ===================== Automatic daily job (no button) =====================

@pytest.fixture
def hr_account(db, make_employee):
    hr_emp = make_employee()
    db.add(UserAccount(employee_id=hr_emp.id, username="hr", password_hash="x", system_role=SystemRole.HR_ADMIN))
    db.commit()
    return hr_emp


def test_job_in_january_carries_over_last_year(db, hr_account, make_employee, vacation):
    emp = make_employee()
    entitlement(db, emp, vacation, 2026, 24, used=4)  # 20 left -> 5 carried

    text = year_end_job.run_year_end_job(db, today=date(2027, 1, 2))

    new = db.query(AbsenceEntitlement).filter_by(employee_id=emp.id, leave_period=2027).one()
    assert new.carried_over_amount == 5
    assert "1 changed" in text
    assert "expiry" not in text  # before 31 March


def test_job_in_april_removes_unused_carried_days_once(db, hr_account, make_employee, vacation):
    emp = make_employee()
    e = entitlement(db, emp, vacation, 2027, 30, carried=5, used=2)

    year_end_job.run_year_end_job(db, today=date(2027, 4, 1))
    year_end_job.run_year_end_job(db, today=date(2027, 4, 2))  # next day: nothing twice

    db.refresh(e)
    assert e.carried_over_amount == 2


def test_job_runs_every_day_without_doing_anything_twice(db, hr_account, make_employee, vacation):
    emp = make_employee()
    entitlement(db, emp, vacation, 2026, 24, used=21)  # 3 left

    year_end_job.run_year_end_job(db, today=date(2027, 1, 2))
    year_end_job.run_year_end_job(db, today=date(2027, 1, 3))

    new = db.query(AbsenceEntitlement).filter_by(employee_id=emp.id, leave_period=2027).one()
    assert new.carried_over_amount == 3


def test_job_needs_an_hr_admin(db, make_employee, vacation):
    assert year_end_job.run_year_end_job(db, today=date(2027, 1, 2)).startswith("skipped")


def test_job_is_off_in_tests():
    assert year_end_job.job_enabled() is False
