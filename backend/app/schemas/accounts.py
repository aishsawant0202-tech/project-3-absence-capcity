from datetime import datetime

from pydantic import Field

from app.models.user_account import AccountStatus, SystemRole
from app.schemas.team import CamelModel


class AccountCreate(CamelModel):
    employee_id: int = Field(gt=0)
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=8, max_length=128)
    system_role: SystemRole = SystemRole.EMPLOYEE


class AccountRead(CamelModel):
    model_config = CamelModel.model_config | {"from_attributes": True}

    id: int
    employee_id: int
    username: str
    system_role: SystemRole
    status: AccountStatus
    must_change_password: bool
    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime


class AccountUpdate(CamelModel):
    system_role: SystemRole | None = None
    status: AccountStatus | None = None