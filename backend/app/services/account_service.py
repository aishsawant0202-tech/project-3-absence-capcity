"""Business rules for user accounts (Member 4 – Account Management)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import (
    ACCOUNT_ALREADY_EXISTS,
    EMPLOYEE_INACTIVE,
    LEAD_NOT_ELIGIBLE,
    NOT_FOUND,
    TEAM_LEAD_REASSIGN_FIRST,
    USERNAME_TAKEN,
    VALIDATION_ERROR,
    ApiError,
)
from app.models import (
    AccountStatus,
    Employee,
    EmployeeStatus,
    SystemRole,
    UserAccount,
)
from app.security import hash_password
from app.services import team_service


def _username_taken(db: Session, username: str) -> bool:
    """Check whether another account already uses this username."""
    stmt = select(UserAccount.id).where(
        UserAccount.username == username
    )
    return db.execute(stmt).first() is not None


def create_account(db: Session, data) -> UserAccount:
    """Create an account for an existing active employee."""

    employee = db.get(Employee, data.employee_id)

    if employee is None:
        raise ApiError(404, NOT_FOUND, "Employee not found.")

    if employee.status != EmployeeStatus.ACTIVE:
        raise ApiError(
            409,
            EMPLOYEE_INACTIVE,
            "An account cannot be created for an inactive employee.",
        )

    existing_account = db.scalars(
        select(UserAccount).where(
            UserAccount.employee_id == employee.id
        )
    ).first()

    if existing_account is not None:
        raise ApiError(
            409,
            ACCOUNT_ALREADY_EXISTS,
            "This employee already has a user account.",
        )

    if _username_taken(db, data.username):
        raise ApiError(
            409,
            USERNAME_TAKEN,
            "This username is already in use.",
        )

    # TEAM_LEAD is allowed here: the employee leads no team yet (no account -> no lead),
    # so they can log in and create their own team (POST /api/v1/teams).

    account = UserAccount(
        employee_id=employee.id,
        username=data.username,
        password_hash=hash_password(data.password),
        system_role=data.system_role,
        status=AccountStatus.ACTIVE,
        must_change_password=True,
    )

    db.add(account)
    db.commit()
    db.refresh(account)

    return account


def list_accounts(db: Session) -> list[UserAccount]:
    """Return all user accounts, sorted by username."""
    stmt = select(UserAccount).order_by(
        UserAccount.username,
        UserAccount.id,
    )
    return list(db.scalars(stmt))


def get_account(db: Session, account_id: int) -> UserAccount:
    """Return one account or raise 404."""
    account = db.get(UserAccount, account_id)

    if account is None:
        raise ApiError(404, NOT_FOUND, "User account not found.")

    return account


def update_account(
    db: Session,
    account: UserAccount,
    data,
) -> UserAccount:
    """Update an account's role or status."""

    changes = data.model_dump(exclude_unset=True)

    if not changes:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "At least one account field must be provided.",
        )

    new_role = changes.get("system_role")

    employee = db.get(Employee, account.employee_id)

    # Promote to TEAM_LEAD: HR Admin makes someone a lead *before* they have a team, so they
    # can create it (only a TEAM_LEAD creates teams). Leads of existing teams are still set
    # with PATCH /api/v1/teams/{id}/lead.
    if (
        new_role == SystemRole.TEAM_LEAD
        and account.system_role != SystemRole.TEAM_LEAD
        and (employee is None or employee.status != EmployeeStatus.ACTIVE)
    ):
        raise ApiError(
            409,
            LEAD_NOT_ELIGIBLE,
            "Only an active employee can be team lead.",
        )

    # Demote a TEAM_LEAD: only when they lead no team, so no active team is left without a lead.
    if (
        account.system_role == SystemRole.TEAM_LEAD
        and new_role is not None
        and new_role != SystemRole.TEAM_LEAD
    ):
        team = team_service.team_led_by(db, account.employee_id)
        if team is not None:
            raise ApiError(
                409,
                TEAM_LEAD_REASSIGN_FIRST,
                f'This employee leads team "{team.name}". Assign a new team lead first.',
            )

    if (
        changes.get("status") == AccountStatus.ACTIVE
        and employee is not None
        and employee.status != EmployeeStatus.ACTIVE
    ):
        raise ApiError(
            409,
            EMPLOYEE_INACTIVE,
            "An account linked to an inactive employee cannot be activated.",
        )

    for field, value in changes.items():
        setattr(account, field, value)

    db.commit()
    db.refresh(account)

    return account