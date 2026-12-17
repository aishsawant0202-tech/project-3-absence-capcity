"""Pydantic schemas for the approval API (Member 3 – Approval Management).

Python fields are snake_case; CamelModel turns them into camelCase JSON.
Read schemas are built by the service (names come from other tables), so no from_attributes.
"""

from datetime import date, datetime
from decimal import Decimal

from pydantic import ConfigDict, Field, field_validator

from app.models import AbsenceRequestStatus, ApprovalDecision
from app.schemas.team import CamelModel


# ===================== AP-01: pending list =====================

class PendingApprovalRead(CamelModel):
    """One pending absence request the caller may decide."""

    id: int
    employee_id: int
    employee_name: str
    team_id: int | None
    team_name: str | None
    absence_type_id: int
    absence_type_name: str
    start_date: date
    end_date: date
    working_days: int = Field(description="Monday to Friday between start and end date")
    substitute_employee_id: int | None
    substitute_name: str | None
    employee_comment: str | None
    status: AbsenceRequestStatus
    created_at: datetime


# ===================== AP-02: review one request =====================

class CapacityDayRead(CamelModel):
    """Team capacity on one working day of the requested period (Member 4's calculation)."""

    date: date
    min_required_fte: Decimal
    available_fte: Decimal = Field(description="With the approved absences as of now")
    available_if_approved_fte: Decimal = Field(description="If this request is approved as well")
    below_minimum_if_approved: bool


class SubstituteOptionRead(CamelModel):
    """An active colleague from the requester's team who could stand in (AP-04)."""

    employee_id: int
    name: str
    available: bool = Field(description="No approved absence in the requested period")
    has_pending_absence: bool = Field(description="Has a pending request in the period (warning only)")


class EntitlementPeriodRead(CamelModel):
    """The requester's balance in one leave period touched by the request."""

    leave_period: int
    working_days: int
    remaining_fte_days: Decimal | None = Field(description="Remaining days now; None if there is no entitlement")
    remaining_after_approval: Decimal | None = Field(
        description="Remaining days after this request is approved; None once it is decided or without entitlement"
    )
    sufficient: bool | None = Field(description="Enough days left; None once the request is decided")


class EntitlementContextRead(CamelModel):
    """Remaining entitlement of the requester for this request (AP-02)."""

    deducts_entitlement: bool = Field(description="False: this absence type does not use the annual leave")
    periods: list[EntitlementPeriodRead]


class ValidationResultRead(CamelModel):
    """Result of the same checks that run on submission and again on approval."""

    valid: bool
    code: str | None
    message: str | None


class ApprovalDecisionRead(CamelModel):
    """A recorded decision: who, when, what and why."""

    id: int
    absence_request_id: int
    decision: ApprovalDecision
    approver_employee_id: int
    approver_name: str
    rejection_reason: str | None
    approver_comment: str | None
    previous_substitute_employee_id: int | None
    final_substitute_employee_id: int | None
    decided_at: datetime


class ApprovalDetailRead(PendingApprovalRead):
    """A request as the approver sees it, with the context needed for the decision."""

    requires_substitute: bool
    substitute_available: bool | None = Field(
        description="False if the requested substitute has an approved absence in the period; None without substitute"
    )
    can_decide: bool = Field(description="True if the caller may approve / reject it now")
    decision: ApprovalDecisionRead | None
    capacity: list[CapacityDayRead] | None = Field(description="None if the requester has no team")
    entitlement: EntitlementContextRead
    validation: ValidationResultRead | None = Field(
        description="Entitlement, blackout and working-day check as of now; None once the request is decided"
    )
    substitute_options: list[SubstituteOptionRead]


# ===================== AP-03: decide =====================

def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


class ApproveRequest(CamelModel):
    """Body for PATCH /api/v1/approvals/{id}/approve (whole body optional).

    substituteEmployeeId (AP-04): send it to replace the substitute; null removes it; leave it out to keep it.
    """

    model_config = CamelModel.model_config | ConfigDict(extra="forbid")

    comment: str | None = Field(default=None, max_length=1000)
    substitute_employee_id: int | None = Field(default=None, gt=0)

    @field_validator("comment")
    @classmethod
    def clean_comment(cls, value: str | None) -> str | None:
        return _clean(value)


class RejectRequest(CamelModel):
    """Body for PATCH /api/v1/approvals/{id}/reject. A reason is required (open point 3)."""

    model_config = CamelModel.model_config | ConfigDict(extra="forbid")

    reason: str = Field(max_length=1000, examples=["Release week – the team is below minimum capacity."])

    @field_validator("reason")
    @classmethod
    def reason_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("A rejection reason is required.")
        return value


# ===================== AP-05: history =====================

class ApprovalHistoryRead(ApprovalDecisionRead):
    """A decision together with the request it belongs to."""

    employee_id: int
    employee_name: str
    absence_type_name: str
    start_date: date
    end_date: date
    status: AbsenceRequestStatus


# ===================== AP-05: notifications =====================

class NotificationRead(CamelModel):
    """An in-app notification. Contains the status and the dates only, never the reason."""

    model_config = CamelModel.model_config | ConfigDict(from_attributes=True)

    id: int
    notification_type: str
    absence_request_id: int | None
    message: str
    start_date: date | None
    end_date: date | None
    created_at: datetime
    read_at: datetime | None
