"""Business rules for user accounts (Member 4 – Account Management)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import (
    ACCOUNT_ALREADY_EXISTS,
    EMPLOYEE_INACTIVE,
    NOT_FOUND,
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

    if data.system_role == SystemRole.TEAM_LEAD:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "Assign the TEAM_LEAD role through the team lead assignment endpoint.",
        )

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

    if new_role == SystemRole.TEAM_LEAD:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "Assign the TEAM_LEAD role through the team lead assignment endpoint.",
        )

    if (
        account.system_role == SystemRole.TEAM_LEAD
        and new_role is not None
        and new_role != SystemRole.TEAM_LEAD
    ):
        raise ApiError(
            409,
            VALIDATION_ERROR,
            "Assign another team lead before changing this account's role.",
        )

    employee = db.get(Employee, account.employee_id)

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