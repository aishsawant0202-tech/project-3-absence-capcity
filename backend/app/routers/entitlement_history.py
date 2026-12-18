"""Entitlement correction, update, carry-over and history API (Member 2, US-E06, US-E04, US-E05)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, get_current_user, require_role
from app.models import SystemRole
from app.schemas.entitlement import EntitlementRead
from app.schemas.entitlement_history import (
    CarryOverCreate,
    YearEndReport,
    YearEndRun,
    EntitlementAdjustmentCreate,
    EntitlementHistoryRead,
    EntitlementUpdate,
)
from app.services import entitlement_history_service


router = APIRouter(prefix="/api/v1/entitlements", tags=["Entitlement History"])


@router.post(
    "/{entitlement_id}/adjustments",
    response_model=EntitlementHistoryRead,
    status_code=status.HTTP_201_CREATED,
    summary="Correct an entitlement with a reason (HR Admin only)",
    description="`amount` is the difference: positive adds days, negative removes days. "
                "Every correction is saved in the history.",
)
def create_adjustment(
    entitlement_id: int,
    data: EntitlementAdjustmentCreate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(SystemRole.HR_ADMIN)),
):
    return entitlement_history_service.create_adjustment(db, user, entitlement_id, data)


@router.get(
    "/{entitlement_id}/history",
    response_model=list[EntitlementHistoryRead],
    summary="View the change history of an entitlement (HR Admin, or the employee themself)",
)
def list_history(
    entitlement_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return entitlement_history_service.list_history(db, user, entitlement_id)


# ===================== US-E04: update =====================

@router.put(
    "/{entitlement_id}",
    response_model=EntitlementRead,
    summary="Set a new total allocation (HR Admin only)",
    description="Use this when the contract changes, for example part-time. "
                "Send the new total, not the difference. The change is saved in the history as UPDATE.",
    tags=["Entitlements"],
)
def update_entitlement(
    entitlement_id: int,
    data: EntitlementUpdate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(SystemRole.HR_ADMIN)),
):
    return entitlement_history_service.update_entitlement(db, user, entitlement_id, data)


# ===================== US-E05: carry-over =====================

@router.post(
    "/{entitlement_id}/carry-over",
    response_model=EntitlementRead,
    summary="Carry unused days over into the next leave period (HR Admin only)",
    description="`entitlement_id` is the OLD period (for example 2026). "
                "The entitlement for the next period must already exist. "
                "Leave `amount` empty to carry over all remaining days. "
                "Returns the entitlement of the new period. Saved in the history as CARRY_OVER.",
    tags=["Entitlements"],
)
def carry_over(
    entitlement_id: int,
    data: CarryOverCreate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(SystemRole.HR_ADMIN)),
):
    return entitlement_history_service.carry_over(db, user, entitlement_id, data)



# ===================== US-E05: year-end job for everybody (German law, BUrlG section 7) =====================

@router.post(
    "/carry-over/run",
    response_model=YearEndReport,
    summary="Year-end: carry over remaining days of ALL employees (HR Admin only)",
    description="Send the OLD year, for example `{\"year\": 2026}`. Every remaining day of 2026 moves into 2027 "
                "(the 2027 entitlement must exist). Carried-over days can be used until 31 March. "
                "Returns one line per entitlement: CARRIED or SKIPPED with the reason.",
    tags=["Entitlements"],
)
def run_year_end_carry_over(
    data: YearEndRun,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(SystemRole.HR_ADMIN)),
):
    return entitlement_history_service.run_year_end_carry_over(db, user, data.year)


@router.post(
    "/carry-over/expire",
    response_model=YearEndReport,
    summary="After 31 March: remove unused carried-over days (HR Admin only)",
    description="Send the NEW year, for example `{\"year\": 2027}`. Allowed only after 31 March of that year. "
                "Carried-over days that were not used expire and are saved in the history as EXPIRY.",
    tags=["Entitlements"],
)
def run_carry_over_expiry(
    data: YearEndRun,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(SystemRole.HR_ADMIN)),
):
    return entitlement_history_service.run_carry_over_expiry(db, user, data.year)
