from app.dependencies import get_current_user
from app.main import app
from datetime import date

import pytest

from app.models import (
    AccountStatus,
    Employee,
    EmployeeStatus,
    EmploymentType,
    SystemRole,
    UserAccount,
)
from app.security import hash_password


@pytest.fixture
def auth_account(db, make_employee):
    """Create an active employee and a real account for authentication tests."""
    employee = make_employee()

    account = UserAccount(
        employee_id=employee.id,
        username="test.user",
        password_hash=hash_password("InitialPass123!"),
        system_role=SystemRole.EMPLOYEE,
        status=AccountStatus.ACTIVE,
        must_change_password=False,
    )

    db.add(account)
    db.commit()
    db.refresh(account)

    return account


def login(client, password="InitialPass123!"):
    return client.post(
        "/api/auth/login",
        json={
            "username": "test.user",
            "password": password,
        },
    )


def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


def test_login_success(client, auth_account):
    response = login(client)

    assert response.status_code == 200

    data = response.json()
    assert data["access_token"]
    assert data["token_type"] == "bearer"
    assert data["must_change_password"] is False
    assert auth_account.last_login_at is not None


def test_login_wrong_password_returns_401(client, auth_account):
    response = login(client, password="WrongPassword123!")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_login_unknown_username_returns_401(client):
    response = client.post(
        "/api/auth/login",
        json={
            "username": "unknown.user",
            "password": "InitialPass123!",
        },
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_login_inactive_account_returns_401(client, db, auth_account):
    auth_account.status = AccountStatus.INACTIVE
    db.commit()

    response = login(client)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_login_inactive_employee_returns_401(client, db, auth_account):
    employee = db.get(Employee, auth_account.employee_id)
    employee.status = EmployeeStatus.INACTIVE
    db.commit()

    response = login(client)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_get_me_returns_authenticated_user(client, auth_account):
    token = login(client).json()["access_token"]

    response = client.get(
        "/api/auth/me",
        headers=auth_headers(token),
    )

    assert response.status_code == 200

    data = response.json()
    assert data["id"] == auth_account.id
    assert data["employee_id"] == auth_account.employee_id
    assert data["username"] == "test.user"
    assert data["role"] == "EMPLOYEE"
    assert data["status"] == "ACTIVE"
    assert data["must_change_password"] is False
    assert data["first_name"] == "First1"
    assert data["last_name"] == "Last1"


def test_get_me_without_token_returns_401(client):
    response = client.get("/api/auth/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_change_password_success(client, auth_account):
    token = login(client).json()["access_token"]

    response = client.post(
        "/api/auth/change-password",
        headers=auth_headers(token),
        json={
            "current_password": "InitialPass123!",
            "new_password": "NewSecurePass456!",
        },
    )

    assert response.status_code == 200
    assert response.json()["message"] == "Password changed successfully."
    assert auth_account.must_change_password is False

    # Verify that the new password works for login.
    new_login = login(client, password="NewSecurePass456!")
    assert new_login.status_code == 200

    # Verify that the old password no longer works.
    old_login = login(client, password="InitialPass123!")
    assert old_login.status_code == 401


def test_change_password_wrong_current_password_returns_401(
    client, auth_account
):
    token = login(client).json()["access_token"]

    response = client.post(
        "/api/auth/change-password",
        headers=auth_headers(token),
        json={
            "current_password": "WrongPassword123!",
            "new_password": "NewSecurePass456!",
        },
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_change_password_same_password_returns_400(client, auth_account):
    token = login(client).json()["access_token"]

    response = client.post(
        "/api/auth/change-password",
        headers=auth_headers(token),
        json={
            "current_password": "InitialPass123!",
            "new_password": "InitialPass123!",
        },
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_forced_password_change_is_reported_on_login(
    client, db, auth_account
):
    auth_account.must_change_password = True
    db.commit()

    response = login(client)

    assert response.status_code == 200
    assert response.json()["must_change_password"] is True



def test_forced_password_change_blocks_protected_route(
    client, db, auth_account
):
    auth_account.must_change_password = True
    db.commit()

    token = login(client).json()["access_token"]

    # Temporarily remove the test-only authentication override.
    fake_dependency = app.dependency_overrides.pop(
        get_current_user, None
    )

    try:
        # /me remains available during mandatory password change.
        me_response = client.get(
            "/api/auth/me",
            headers=auth_headers(token),
        )

        assert me_response.status_code == 200
        assert me_response.json()["must_change_password"] is True

        # The real authentication dependency should block this route.
        response = client.get(
            "/api/v1/teams",
            headers=auth_headers(token),
        )

        assert response.status_code == 403
        assert response.json()["error"]["code"] == "FORBIDDEN"

    finally:
        # Restore the test-only override for fixture cleanup.
        if fake_dependency is not None:
            app.dependency_overrides[get_current_user] = fake_dependency



def test_forced_password_change_allows_change_password(
    client, db, auth_account
):
    auth_account.must_change_password = True
    db.commit()

    token = login(client).json()["access_token"]

    response = client.post(
        "/api/auth/change-password",
        headers=auth_headers(token),
        json={
            "current_password": "InitialPass123!",
            "new_password": "NewSecurePass456!",
        },
    )

    assert response.status_code == 200
    assert auth_account.must_change_password is False
