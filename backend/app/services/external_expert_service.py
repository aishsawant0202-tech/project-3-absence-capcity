"""Ask Group 6 for external experts when a team has a capacity gap (Member 3, Sprint 3, US-S3-02).

PURPOSE
1. The Team Lead describes the gap: role, level, period, size in FTE, answer deadline.
2. We split the gap into positions (Group 6 takes one position per request, fte at most 1;
   our app only knows 1.0 full-time and 0.5 part-time): 1.5 -> 1.0 + 0.5.
3. Every position is saved here FIRST (status NOT_SENT), then sent to Group 6.
   If Group 6 cannot be reached, nothing is lost: the Team Lead can retry later.
   A retry sends the same sourceReference, and Group 6 then returns the existing request
   instead of creating a second one, so a retry is always safe.
4. We store Group 6's requestId, so the status (US-S3-03) and the expert event (US-S3-01)
   can be matched to our row and our fte.
"""

import os
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import CurrentUser
from app.errors import FORBIDDEN, INVALID_STATUS, NOT_FOUND, TEAM_INACTIVE, VALIDATION_ERROR, ApiError
from app.models import ExternalExpertRequest, SystemRole, Team, TeamStatus
from app.models.external_expert_request import OPEN_STATUSES, STATUS_NOT_SENT
from app.schemas.external_expert import ExternalExpertRequestCreate
from app.services import group6_client
from app.services.public_holidays import is_working_day

FULL_TIME = Decimal("1.0")
PART_TIME = Decimal("0.5")


def _reference_prefix() -> str:
    """Prefix of our sourceReference. Different per environment (local / Azure), so test
    requests from a laptop never collide with the ones from Azure in Group 6's database."""
    return os.getenv("GROUP6_REFERENCE_PREFIX", "g3").strip() or "g3"


def _get_team(db: Session, team_id: int) -> Team:
    team = db.get(Team, team_id)
    if team is None:
        raise ApiError(404, NOT_FOUND, "Team not found.")
    return team


def _require_lead(db: Session, user: CurrentUser, team_id: int) -> Team:
    team = _get_team(db, team_id)
    if user.role != SystemRole.TEAM_LEAD or team.team_lead_employee_id != user.employee_id:
        raise ApiError(403, FORBIDDEN, "Only the team lead of this team can request external experts.")
    return team


def _require_lead_or_hr(db: Session, user: CurrentUser, team_id: int) -> Team:
    team = _get_team(db, team_id)
    if user.role == SystemRole.HR_ADMIN:
        return team
    if user.role == SystemRole.TEAM_LEAD and team.team_lead_employee_id == user.employee_id:
        return team
    raise ApiError(403, FORBIDDEN, "Only the team lead of this team or HR can see its external expert requests.")


def working_days(start: date, end: date) -> int:
    """Hesse working days from start to end (both included)."""
    days, current = 0, start
    while current <= end:
        if is_working_day(current):
            days += 1
        current += timedelta(days=1)
    return days


def split_into_positions(gap_fte: Decimal) -> list[Decimal]:
    """1.5 -> [1.0, 0.5]; 2.0 -> [1.0, 1.0]; 0.5 -> [0.5]. Only steps of 0.5 are allowed."""
    if gap_fte <= 0 or (gap_fte * 2) % 1 != 0:
        raise ApiError(400, VALIDATION_ERROR, "FTE must be 0.5, 1.0, 1.5 ... (steps of 0.5).")
    full = int(gap_fte // FULL_TIME)
    positions = [FULL_TIME] * full
    if gap_fte - full > 0:
        positions.append(PART_TIME)
    return positions


def _validate(data: ExternalExpertRequestCreate, today: date) -> int:
    if data.end_date <= data.start_date:
        raise ApiError(400, VALIDATION_ERROR, "End date must be after the start date.")
    if data.response_deadline >= data.start_date:
        raise ApiError(400, VALIDATION_ERROR, "Response deadline must be before the start date.")
    if data.response_deadline < today:
        raise ApiError(400, VALIDATION_ERROR, "Response deadline must not be in the past.")
    days = working_days(data.start_date, data.end_date)
    if days == 0:
        raise ApiError(400, VALIDATION_ERROR, "The period has no working days.")
    return days


def _payload(row: ExternalExpertRequest) -> dict:
    """The body Group 6 expects for POST /api/requests (camelCase, contract 0.13.0-draft)."""
    return {
        "source": "GROUP3_CAPACITY_GAP",
        "sourceReference": row.source_reference,
        "teamId": str(row.team_id),
        "roleId": row.role_id,
        "seniorityLevel": row.seniority_level,
        "startDate": row.start_date.isoformat(),
        "endDate": row.end_date.isoformat(),
        "fte": float(row.fte),
        "volumePersonDays": float(row.volume_person_days),
        "responseDeadline": row.response_deadline.isoformat(),
    }


def _send(row: ExternalExpertRequest) -> None:
    """Send one position to Group 6 and store the result on the row (no commit here)."""
    try:
        answer = group6_client.create_request(_payload(row))
    except group6_client.Group6Error as error:
        row.status = STATUS_NOT_SENT
        row.last_error = str(error)
        return
    row.group6_request_id = str(answer["requestId"])
    row.status = str(answer.get("status") or "DRAFT")
    row.role_name = answer.get("roleName") or row.role_name
    row.last_error = None


def create_requests(
    db: Session, user: CurrentUser, team_id: int, data: ExternalExpertRequestCreate,
    today: date | None = None,
) -> list[ExternalExpertRequest]:
    team = _require_lead(db, user, team_id)
    if team.status != TeamStatus.ACTIVE:
        raise ApiError(409, TEAM_INACTIVE, "The team is not active.")

    days = _validate(data, today or date.today())
    positions = split_into_positions(data.fte)
    gap_reference = f"{_reference_prefix()}-gap-{uuid.uuid4().hex[:8]}"

    rows = []
    for number, fte in enumerate(positions, start=1):
        row = ExternalExpertRequest(
            team_id=team.id,
            created_by_employee_id=user.employee_id,
            gap_reference=gap_reference,
            position_no=number,
            source_reference=f"{gap_reference}-{number}",
            role_id=data.role_id,
            role_name=data.role_name,
            seniority_level=data.seniority_level.value,
            start_date=data.start_date,
            end_date=data.end_date,
            fte=fte,
            volume_person_days=Decimal(days) * fte,
            response_deadline=data.response_deadline,
            status=STATUS_NOT_SENT,
        )
        db.add(row)
        rows.append(row)
    db.commit()  # saved before we call Group 6: nothing is lost if the call fails

    for row in rows:
        _send(row)
    db.commit()
    for row in rows:
        db.refresh(row)
    return rows


def retry(db: Session, user: CurrentUser, request_id: int) -> ExternalExpertRequest:
    row = db.get(ExternalExpertRequest, request_id)
    if row is None:
        raise ApiError(404, NOT_FOUND, "External expert request not found.")
    _require_lead(db, user, row.team_id)
    if row.status != STATUS_NOT_SENT:
        raise ApiError(409, INVALID_STATUS, "This request was already sent to Group 6.")
    _send(row)
    db.commit()
    db.refresh(row)
    return row


def list_for_team(db: Session, user: CurrentUser, team_id: int) -> list[ExternalExpertRequest]:
    _require_lead_or_hr(db, user, team_id)
    stmt = (
        select(ExternalExpertRequest)
        .where(ExternalExpertRequest.team_id == team_id)
        .order_by(ExternalExpertRequest.created_at.desc(), ExternalExpertRequest.id.desc())
    )
    return list(db.scalars(stmt).all())


# ---------- US-S3-03: status from Group 6 ----------

def refresh_statuses(db: Session, user: CurrentUser, team_id: int) -> dict:
    """Ask Group 6 for the current status of every OPEN request of the team.

    Only DRAFT, APPROVED and SENT can still change. REJECTED, ORDERED, CANCELLED are final
    and NOT_SENT has no Group 6 request yet, so they are not asked. If Group 6 cannot answer,
    the old status stays and we report it.
    """
    _require_lead_or_hr(db, user, team_id)
    rows = [
        row for row in list_for_team(db, user, team_id)
        if row.status in OPEN_STATUSES and row.group6_request_id
    ]
    changed, failed, message = 0, 0, None
    now = datetime.now(timezone.utc)
    for row in rows:
        try:
            answer = group6_client.get_request(row.group6_request_id)
        except group6_client.Group6Error as error:
            failed += 1
            message = str(error)
            if error.kind in ("NOT_CONFIGURED", "UNREACHABLE"):
                break  # the others would fail the same way
            continue
        new_status = str(answer.get("status") or row.status)
        if new_status != row.status:
            changed += 1
        row.status = new_status
        row.rejection_reason = answer.get("rejectionReason") or row.rejection_reason
        row.status_checked_at = now
    db.commit()
    return {
        "checked": len(rows),
        "changed": changed,
        "failed": failed,
        "message": message,
        "requests": list_for_team(db, user, team_id),
    }