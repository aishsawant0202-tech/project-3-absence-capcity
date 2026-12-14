"""Schemas for entitlement corrections and history (Member 2, US-E06)."""

from datetime import datetime
from decimal import Decimal

from pydantic import Field, field_validator

from app.schemas.team import CamelModel


class EntitlementAdjustmentCreate(CamelModel):
    """Data HR Admin sends to correct an entitlement."""

    # Positive adds days, negative removes days. Zero is not allowed.
    amount: Decimal = Field(ge=-365, le=365, decimal_places=1)
    reason: str = Field(min_length=1, max_length=500)

    @field_validator("amount")
    @classmethod
    def not_zero(cls, value: Decimal) -> Decimal:
        if value == 0:
            raise ValueError("Amount must not be 0")
        return value

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Reason must not be empty")
        return cleaned


class EntitlementHistoryRead(CamelModel):
    """One history entry returned by the API."""

    model_config = CamelModel.model_config | {"from_attributes": True}

    id: int
    entitlement_id: int
    change_type: str
    amount: float
    old_value: float
    new_value: float
    reason: str
    changed_by_employee_id: int
    created_at: datetime
