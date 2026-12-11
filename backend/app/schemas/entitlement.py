"""Schemas for leave entitlements (Member 2, US-E02)."""

from datetime import datetime
from decimal import Decimal

from pydantic import Field, computed_field

from app.schemas.team import CamelModel


class EntitlementCreate(CamelModel):
    """Data HR Admin sends to allocate leave to an employee."""

    employee_id: int = Field(gt=0)
    absence_type_id: int = Field(gt=0)
    leave_period: int = Field(ge=2000, le=2100)
    allocated_amount: Decimal = Field(ge=0, le=365, decimal_places=1)


class EntitlementRead(CamelModel):
    """Entitlement returned by the API, including the remaining balance."""

    model_config = CamelModel.model_config | {"from_attributes": True}

    id: int
    employee_id: int
    absence_type_id: int
    leave_period: int
    allocated_amount: float
    carried_over_amount: float
    used_amount: float
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def remaining_amount(self) -> float:
        """Days still available: allocated + carried over - used."""
        return self.allocated_amount + self.carried_over_amount - self.used_amount