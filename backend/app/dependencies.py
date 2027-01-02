
"""Shared request dependencies for authentication and authorization."""

from dataclasses import dataclass
import hmac
import os
import jwt
from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import FORBIDDEN, UNAUTHENTICATED, ApiError
from app.models import (
    AccountStatus,
    Employee,
    EmployeeStatus,
    SystemRole,
    Team,
    UserAccount,
)
from app.security import decode_access_token


bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    role: SystemRole
    employee_id: int


def get_authenticated_account(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> UserAccount:
    """Authenticate the token and return the active account.

    This dependency allows accounts that still need to change
    their password. Use it only for authentication-related routes.
    """

    if credentials is None or credentials.scheme.lower() != "bearer":
        raise ApiError(401, UNAUTHENTICATED, "Not logged in.")

    token = credentials.credentials.strip()

    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise ApiError(
            401,
            UNAUTHENTICATED,
            "Invalid or expired authentication token.",
        )

    account = db.get(UserAccount, user_id)

    if account is None or account.status != AccountStatus.ACTIVE:
        raise ApiError(401, UNAUTHENTICATED, "Account is not active.")

    employee = db.get(Employee, account.employee_id)

    if employee is None or employee.status != EmployeeStatus.ACTIVE:
        raise ApiError(401, UNAUTHENTICATED, "Employee is not active.")

    return account


def get_current_user(
    account: UserAccount = Depends(get_authenticated_account),
) -> CurrentUser:
    """Return the authenticated user, enforcing mandatory password changes."""

    if account.must_change_password:
        raise ApiError(
            403,
            FORBIDDEN,
            "You must change your password before accessing this resource.",
        )

    return CurrentUser(
        role=account.system_role,
        employee_id=account.employee_id,
    )


def require_role(*allowed: SystemRole):
    """Require one of the specified system roles."""

    def checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in allowed:
            raise ApiError(403, FORBIDDEN, "Not allowed.")
        return user

    return checker


def require_lead_of_team(
    team_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> Team:
    """Require the caller to be the lead of the requested team."""

    from app.services import team_service

    team = team_service.get_team(db, team_id)

    if (
        user.role != SystemRole.TEAM_LEAD
        or team.team_lead_employee_id != user.employee_id
    ):
        raise ApiError(
            403,
            FORBIDDEN,
            "Only the team lead of this team can do this.",
        )

    return team


def require_team_lead_or_hr(
    team_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> Team:
    """Require HR Admin access or leadership of the requested team."""

    from app.services import team_service

    team = team_service.get_team(db, team_id)

    if user.role == SystemRole.HR_ADMIN:
        return team

    if (
        user.role != SystemRole.TEAM_LEAD
        or team.team_lead_employee_id != user.employee_id
    ):
        raise ApiError(
            403,
            FORBIDDEN,
            "Only HR administrators or the team lead can access this forecast.",
        )

    return team

def require_group5_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> None:
    """Authenticate Group 5 using a dedicated read-only integration API key."""

    expected_key = os.getenv("GROUP5_API_KEY")

    if not expected_key:
        raise ApiError(
            503,
            "GROUP5_UNAVAILABLE",
            "Group 5 integration authentication is not configured.",
        )

    if not x_api_key or not hmac.compare_digest(x_api_key, expected_key):
        raise ApiError(
            401,
            UNAUTHENTICATED,
            "Invalid or missing Group 5 API key.",
        )
