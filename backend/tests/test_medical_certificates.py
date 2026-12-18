"""Tests for doctor's notes (eAU) of sick leave (Member 2, US-E11).

German law (EFZG section 5): sick leave of MORE than 3 calendar days needs a doctor's note.
"""

from datetime import date

import pytest

from app.models import AbsenceRequest, AbsenceRequestStatus, AbsenceType
from tests.conftest import headers

URL = "/api/v1/medical-certificates"


@pytest.fixture
def sick(db):
    t = AbsenceType(code="SICK", name="Sick leave", deducts_entitlement=False, medical_certificate_after_days=3)
    db.add(t)
    db.commit()
    return t


@pytest.fixture
def vacation(db):
    t = AbsenceType(code="VACATION", name="Vacation", deducts_entitlement=True)
    db.add(t)
    db.commit()
    return t


@pytest.fixture
def hr(make_employee):
    return headers("HR_ADMIN", make_employee().id)


def absence(db, employee, absence_type, start, end, status=AbsenceRequestStatus.APPROVED):
    r = AbsenceRequest(
        employee_id=employee.id,
        absence_type_id=absence_type.id,
        start_date=start,
        end_date=end,
        status=status,
    )
    db.add(r)
    db.commit()
    db.refresh(r)
    return r


def test_sick_leave_longer_than_3_days_needs_a_note(client, db, hr, make_employee, sick):
    emp = make_employee()
    long_one = absence(db, emp, sick, date(2027, 1, 4), date(2027, 1, 7))   # 4 days
    absence(db, emp, sick, date(2027, 2, 1), date(2027, 2, 3))              # 3 days: no note

    r = client.get(URL, headers=hr)

    assert r.status_code == 200
    assert [i["absenceRequestId"] for i in r.json()] == [long_one.id]
    assert r.json()[0]["calendarDays"] == 4
    assert r.json()[0]["received"] is False


def test_weekend_counts_as_calendar_days(client, db, hr, make_employee, sick):
    emp = make_employee()
    # Friday to Monday = 4 calendar days (only 2 working days)
    r_ = absence(db, emp, sick, date(2027, 1, 8), date(2027, 1, 11))

    items = client.get(URL, headers=hr).json()

    assert [i["absenceRequestId"] for i in items] == [r_.id]


def test_vacation_and_cancelled_requests_need_no_note(client, db, hr, make_employee, sick, vacation):
    emp = make_employee()
    absence(db, emp, vacation, date(2027, 1, 4), date(2027, 1, 15))
    absence(db, emp, sick, date(2027, 3, 1), date(2027, 3, 10), status=AbsenceRequestStatus.CANCELLED)

    assert client.get(URL, headers=hr).json() == []


def test_confirm_eau(client, db, hr, make_employee, sick):
    emp = make_employee()
    r_ = absence(db, emp, sick, date(2027, 1, 4), date(2027, 1, 8))

    r = client.post(f"{URL}/{r_.id}/confirm", json={"note": " eAU from TK "}, headers=hr)

    assert r.status_code == 201
    assert r.json()["received"] is True
    assert r.json()["note"] == "eAU from TK"
    assert client.get(f"{URL}?onlyMissing=true", headers=hr).json() == []


def test_confirm_twice_is_refused(client, db, hr, make_employee, sick):
    emp = make_employee()
    r_ = absence(db, emp, sick, date(2027, 1, 4), date(2027, 1, 8))
    client.post(f"{URL}/{r_.id}/confirm", json={}, headers=hr)

    r = client.post(f"{URL}/{r_.id}/confirm", json={}, headers=hr)

    assert r.status_code == 409
    assert r.json()["error"]["code"] == "ALREADY_CONFIRMED"


def test_confirm_when_no_note_is_needed(client, db, hr, make_employee, sick):
    emp = make_employee()
    r_ = absence(db, emp, sick, date(2027, 1, 4), date(2027, 1, 5))  # 2 days

    r = client.post(f"{URL}/{r_.id}/confirm", json={}, headers=hr)

    assert r.status_code == 400
    assert r.json()["error"]["code"] == "NOT_REQUIRED"


def test_confirm_unknown_request(client, hr):
    assert client.post(f"{URL}/999/confirm", json={}, headers=hr).status_code == 404


@pytest.mark.parametrize("role", ["EMPLOYEE", "TEAM_LEAD"])
def test_hr_only(client, make_employee, role):
    assert client.get(URL, headers=headers(role, make_employee().id)).status_code == 403


def test_absence_type_api_accepts_the_setting(client, hr):
    r = client.post(
        "/api/v1/absence-types",
        json={"code": "SICK", "name": "Sick leave", "deductsEntitlement": False, "medicalCertificateAfterDays": 3},
        headers=hr,
    )

    assert r.status_code == 201
    assert r.json()["medicalCertificateAfterDays"] == 3

    r = client.put(f"/api/v1/absence-types/{r.json()['id']}", json={"medicalCertificateAfterDays": None}, headers=hr)

    assert r.status_code == 200
    assert r.json()["medicalCertificateAfterDays"] is None


# ===================== Upload by the employee =====================

import base64

PDF = base64.b64encode(b"%PDF-1.4 test note").decode()


@pytest.fixture
def team_with_member(client, db, make_employee):
    from app.models import SystemRole, UserAccount
    lead = make_employee()
    db.add(UserAccount(employee_id=lead.id, username=f"lead{lead.id}", password_hash="x",
                       system_role=SystemRole.TEAM_LEAD))
    db.commit()
    r = client.post("/api/v1/teams", json={"name": "Dev", "minRequiredFte": 1}, headers=headers("TEAM_LEAD", lead.id))
    member = make_employee(team_id=r.json()["id"])
    return lead, member


def upload(client, request_id, employee_id, content_type="application/pdf", data=PDF, name="Krankmeldung Müller.pdf"):
    return client.post(
        f"{URL}/{request_id}/file",
        json={"fileName": name, "contentType": content_type, "dataBase64": data},
        headers=headers("EMPLOYEE", employee_id),
    )


def test_employee_uploads_and_hr_downloads(client, db, hr, make_employee, sick):
    emp = make_employee()
    r_ = absence(db, emp, sick, date(2027, 1, 4), date(2027, 1, 8))

    r = upload(client, r_.id, emp.id)
    assert r.status_code == 201
    assert r.json()["fileUploaded"] is True

    listed = client.get(URL, headers=hr).json()[0]
    assert listed["fileName"] == "Krankmeldung Müller.pdf"

    file = client.get(f"{URL}/{r_.id}/file", headers=hr)
    assert file.status_code == 200
    assert file.content == b"%PDF-1.4 test note"
    assert file.headers["content-type"] == "application/pdf"


def test_team_lead_sees_status_but_not_the_file(client, db, make_employee, sick, team_with_member):
    lead, member = team_with_member
    r_ = absence(db, member, sick, date(2027, 1, 4), date(2027, 1, 8))
    upload(client, r_.id, member.id)

    status = client.get(f"{URL}/{r_.id}/status", headers=headers("TEAM_LEAD", lead.id))
    file = client.get(f"{URL}/{r_.id}/file", headers=headers("TEAM_LEAD", lead.id))

    assert status.status_code == 200
    assert status.json() == {"absenceRequestId": r_.id, "needed": True, "fileUploaded": True, "received": False}
    assert file.status_code == 403


def test_other_employee_cannot_upload_or_see(client, db, make_employee, sick):
    owner, other = make_employee(), make_employee()
    r_ = absence(db, owner, sick, date(2027, 1, 4), date(2027, 1, 8))

    assert upload(client, r_.id, other.id).status_code == 403
    assert client.get(f"{URL}/{r_.id}/status", headers=headers("EMPLOYEE", other.id)).status_code == 403


@pytest.mark.parametrize(
    "content_type, data",
    [
        ("text/plain", PDF),                                                # wrong type
        ("application/pdf", "not base64!"),                                 # broken
        ("application/pdf", base64.b64encode(b"x" * (5 * 1024 * 1024 + 1)).decode()),  # too big
    ],
    ids=["wrong-type", "broken-base64", "too-big"],  # short names: Windows limits the test name length
)
def test_upload_checks_the_file(client, db, make_employee, sick, content_type, data):
    emp = make_employee()
    r_ = absence(db, emp, sick, date(2027, 1, 4), date(2027, 1, 8))

    r = upload(client, r_.id, emp.id, content_type=content_type, data=data)

    assert r.status_code == 400
    assert r.json()["error"]["code"] == "INVALID_FILE"


def test_new_upload_replaces_old_and_is_locked_after_confirm(client, db, hr, make_employee, sick):
    emp = make_employee()
    r_ = absence(db, emp, sick, date(2027, 1, 4), date(2027, 1, 8))
    upload(client, r_.id, emp.id, name="old.pdf")
    upload(client, r_.id, emp.id, name="new.pdf")

    assert client.get(URL, headers=hr).json()[0]["fileName"] == "new.pdf"

    client.post(f"{URL}/{r_.id}/confirm", json={}, headers=hr)
    assert upload(client, r_.id, emp.id).status_code == 409


def test_my_list_shows_only_my_absences(client, db, make_employee, sick):
    me, other = make_employee(), make_employee()
    mine = absence(db, me, sick, date(2027, 1, 4), date(2027, 1, 8))
    absence(db, other, sick, date(2027, 1, 4), date(2027, 1, 8))

    r = client.get(f"{URL}/my", headers=headers("EMPLOYEE", me.id))

    assert [i["absenceRequestId"] for i in r.json()] == [mine.id]
