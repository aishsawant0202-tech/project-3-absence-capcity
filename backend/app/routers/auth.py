
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_authenticated_account
from app.errors import ErrorResponse, ApiError, UNAUTHENTICATED
from app.models import Employee, UserAccount
from app.schemas.auth import (
    LoginRequest,
    TokenResponse,
    CurrentUserResponse,
    ChangePasswordRequest,
)
from app.services import auth_service

router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"],
)


@router.post(
    "/login",
    response_model=TokenResponse,
    responses={
        401: {"model": ErrorResponse},
    },
)
def login(
    data: LoginRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate a user using username and password."""

    result = auth_service.login(
        db=db,
        username=data.username,
        password=data.password,
    )

    return TokenResponse(**result)


@router.get(
    "/me",
    response_model=CurrentUserResponse,
    responses={
        401: {"model": ErrorResponse},
    },
)
def get_me(
    account: UserAccount = Depends(get_authenticated_account),
    db: Session = Depends(get_db),
) -> CurrentUserResponse:
    """Return the currently authenticated user's account details."""

    employee = db.get(Employee, account.employee_id)

    if employee is None:
        raise ApiError(401, UNAUTHENTICATED, "User account not found.")

    return CurrentUserResponse(
        id=account.id,
        employee_id=employee.id,
        username=account.username,
        role=account.system_role.value,
        status=account.status.value,
        must_change_password=account.must_change_password,
        first_name=employee.first_name,
        last_name=employee.last_name,
        email=employee.email,
    )

@router.post(
    "/change-password",
    status_code=200,
    responses={
        401: {"model": ErrorResponse},
        400: {"model": ErrorResponse},
    },
)
def change_password(
    data: ChangePasswordRequest,
    account: UserAccount = Depends(get_authenticated_account),
    db: Session = Depends(get_db),
) -> dict:
    """Change the authenticated user's password."""

    auth_service.change_password(
        db=db,
        account=account,
        current_password=data.current_password,
        new_password=data.new_password,
    )

    return {"message": "Password changed successfully."}