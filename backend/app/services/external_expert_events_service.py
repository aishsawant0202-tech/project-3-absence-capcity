"""Read Group 6's expert events and add the experts to our capacity (Member 3, Sprint 3, US-S3-01).

PURPOSE
1. Ask Group 6 for new events: GET /api/events?after_id=<highest feed id we have>.
2. For each event:
   - already seen (same idempotencyKey or feed id) -> skipped, never applied twice
   - not for one of OUR requests (requestId unknown here) or a type we do not use -> IGNORED
   - ExternalExpertSelected -> new expert (ACTIVE), our request becomes ORDERED
   - ExternalExpertChanged  -> new dates (extension)
   - ExternalExpertCancelled -> CANCELLED, or ENDED_EARLY if the end date moved earlier
3. The fte of the expert comes from OUR request (the event has no fte): 1.0 or 0.5.
4. ACTIVE and ENDED_EARLY experts count in the team capacity (capacity_service).

Every event is stored in group6_events, also ignored ones, so the next call continues
after the last one. A retry of Group 6 has the same idempotencyKey and is skipped.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.dependencies import CurrentUser
from app.errors import FORBIDDEN, ApiError
from app.models import ExternalExpert, ExternalExpertRequest, Group6Event, SystemRole
from app.models.external_expert import (
    COUNTED_STATUSES,
    EVENT_APPLIED,
    EVENT_IGNORED,
    EXPERT_ACTIVE,
    EXPERT_CANCELLED,
    EXPERT_ENDED_EARLY,
)
from app.services import group6_client
from app.services.external_expert_service import _require_lead_or_hr

SELECTED = "ExternalExpertSelected"
CHANGED = "ExternalExpertChanged"
CANCELLED = "ExternalExpertCancelled"
HANDLED_TYPES = (SELECTED, CHANGED, CANCELLED)

PAGE_SIZE = 100
MAX_PAGES = 20  # at most 2000 events per call, then the next call continues


def _flatten(item: dict) -> dict:
    """The event fields may be on the top level or inside payload/data: put them together."""
    event = dict(item)
    for key in ("payload", "data"):
        if isinstance(item.get(key), dict):
            event.update(item[key])
    return event


def _to_date(value) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _to_int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _already_seen(db: Session, feed_id: int | None, key: str | None) -> bool:
    if key and db.scalar(select(Group6Event.id).where(Group6Event.idempotency_key == key)):
        return True
    if feed_id is not None and db.scalar(select(Group6Event.id).where(Group6Event.feed_id == feed_id)):
        return True
    return False


def _apply(db: Session, event: dict, request: ExternalExpertRequest) -> None:
    """Change our data for one Selected / Changed / Cancelled event."""
    event_type = event.get("eventType")
    order_id = str(event.get("orderId") or f"request-{request.group6_request_id}")
    expert = db.scalar(select(ExternalExpert).where(ExternalExpert.order_id == order_id))
    start = _to_date(event.get("startDate")) or (expert.start_date if expert else request.start_date)
    end = _to_date(event.get("endDate")) or (expert.end_date if expert else request.end_date)

    if expert is None:
        expert = ExternalExpert(
            team_id=request.team_id,
            request_id=request.id,
            group6_request_id=request.group6_request_id,
            order_id=order_id,
            fte=request.fte,
            start_date=start,
            end_date=end,
            status=EXPERT_ACTIVE,
            last_event_type=event_type,
        )
        db.add(expert)

    expert.expert_id = str(event.get("expertId")) if event.get("expertId") else expert.expert_id
    expert.role_id = event.get("roleId") or expert.role_id or request.role_id
    expert.role_name = event.get("roleName") or expert.role_name or request.role_name
    expert.seniority_level = event.get("seniorityLevel") or expert.seniority_level or request.seniority_level
    expert.last_event_type = event_type

    if event_type in (SELECTED, CHANGED):
        expert.start_date = start
        expert.end_date = end
        if expert.status != EXPERT_CANCELLED:   # a cancelled order cannot be extended
            expert.status = EXPERT_ACTIVE
        request.status = "ORDERED"
    else:  # CANCELLED
        if expert.start_date <= end < expert.end_date:
            expert.end_date = end           # ended early: counted until the last day
            expert.status = EXPERT_ENDED_EARLY
        else:
            expert.status = EXPERT_CANCELLED
        request.status = "CANCELLED"


def _handle(db: Session, raw: dict) -> str:
    """Store one event and apply it. Returns APPLIED, IGNORED or DUPLICATE."""
    event = _flatten(raw)
    feed_id = _to_int(event.get("id"))
    key = event.get("idempotencyKey") or event.get("eventId")
    key = str(key) if key else None
    if _already_seen(db, feed_id, key):
        return "DUPLICATE"

    event_type = str(event.get("eventType") or "UNKNOWN")
    request_id = str(event.get("requestId")) if event.get("requestId") else None
    request = None
    if request_id:
        request = db.scalar(
            select(ExternalExpertRequest).where(ExternalExpertRequest.group6_request_id == request_id)
        )

    result = EVENT_IGNORED
    if event_type in HANDLED_TYPES and request is not None:
        _apply(db, event, request)
        result = EVENT_APPLIED

    db.add(Group6Event(
        feed_id=feed_id,
        event_id=str(event.get("eventId")) if event.get("eventId") else None,
        event_type=event_type[:60],
        idempotency_key=key,
        group6_request_id=request_id,
        result=result,
    ))
    db.flush()
    return result


def sync_events(db: Session, user: CurrentUser) -> dict:
    """Read all new events from Group 6 (Team Lead or HR Admin)."""
    if user.role not in (SystemRole.TEAM_LEAD, SystemRole.HR_ADMIN):
        raise ApiError(403, FORBIDDEN, "Only a Team Lead or HR Admin can get the updates from Group 6.")

    counts = {"APPLIED": 0, "IGNORED": 0, "DUPLICATE": 0}
    received, message = 0, None
    after_id = db.scalar(select(func.max(Group6Event.feed_id))) or 0

    for _ in range(MAX_PAGES):
        try:
            items = group6_client.get_events(after_id, PAGE_SIZE)
        except group6_client.Group6Error as error:
            message = str(error)
            break
        for raw in items:
            received += 1
            counts[_handle(db, raw)] += 1
            feed_id = _to_int(raw.get("id"))
            if feed_id is not None:
                after_id = max(after_id, feed_id)
        db.commit()
        if len(items) < PAGE_SIZE:
            break

    return {
        "received": received,
        "applied": counts["APPLIED"],
        "ignored": counts["IGNORED"],
        "duplicates": counts["DUPLICATE"],
        "message": message,
    }


def list_for_team(db: Session, user: CurrentUser, team_id: int) -> list[ExternalExpert]:
    _require_lead_or_hr(db, user, team_id)
    stmt = (
        select(ExternalExpert)
        .where(ExternalExpert.team_id == team_id)
        .order_by(ExternalExpert.start_date, ExternalExpert.id)
    )
    return list(db.scalars(stmt).all())


def counted_experts(db: Session, team_id: int, period_start: date, period_end: date) -> list[ExternalExpert]:
    """Experts that add capacity to the team in the period (used by capacity_service)."""
    stmt = select(ExternalExpert).where(
        ExternalExpert.team_id == team_id,
        ExternalExpert.status.in_(COUNTED_STATUSES),
        ExternalExpert.start_date <= period_end,
        ExternalExpert.end_date >= period_start,
    )
    return list(db.scalars(stmt).all())


def external_fte_on(experts: list[ExternalExpert], day: date) -> Decimal:
    return sum((e.fte for e in experts if e.start_date <= day <= e.end_date), Decimal("0.00"))