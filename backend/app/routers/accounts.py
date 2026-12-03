"""API endpoints for user account management (Member 4)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, get_current_user, require_role
from app.models import SystemRole
from app.schemas.accounts import AccountCreate, AccountRead, AccountUpdate
from app.services import account_service

router = APIRouter(
    prefix="/api/v1/accounts",
    tags=["Account Management"],
)


@router.post(
    "",
    response_model=AccountRead,
    status_code=201,
    dependencies=[Depends(require_role(SystemRole.HR_ADMIN))],
)
def create_account(
    data: AccountCreate,
    db: Session = Depends(get_db),
):
    return account_service.create_account(db, data)


@router.get(
    "",
    response_model=list[AccountRead],
    dependencies=[Depends(require_role(SystemRole.HR_ADMIN))],
)
def list_accounts(db: Session = Depends(get_db)):
    return account_service.list_accounts(db)


@router.get(
    "/{account_id}",
    response_model=AccountRead,
    dependencies=[Depends(require_role(SystemRole.HR_ADMIN))],
)
def get_account(
    account_id: int,
    db: Session = Depends(get_db),
):
    return account_service.get_account(db, account_id)


@router.patch(
    "/{account_id}",
    response_model=AccountRead,
    dependencies=[Depends(require_role(SystemRole.HR_ADMIN))],
)
def update_account(
    account_id: int,
    data: AccountUpdate,
    db: Session = Depends(get_db),
):
    account = account_service.get_account(db, account_id)
    return account_service.update_account(db, account, data)