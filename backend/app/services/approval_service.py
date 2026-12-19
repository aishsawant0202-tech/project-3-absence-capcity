"""Business rules for approving and rejecting absence requests (Member 3 – Approval Management).

Who decides a PENDING request (agreed 09.12.2026, open point 4):
- the current lead of the requester's team (teams.team_lead_employee_id, looked up at decision time,
  so after a lead change the new lead gets the open requests);
- HR Admin when the requester leads a team themselves, has no team, or the team has no active lead;
- HR Admin for absence types marked hr_only, e.g. special leave (Member 2, US-E08).
Nobody decides their own request.

Capacity (Member 4) only counts APPROVED requests, so approving here is what makes an absence
reduce team capacity; rejecting leaves capacity untouched.
"""

import logging
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.dependencies import CurrentUser
from app.errors import FORBIDDEN, INVALID_STATUS, NOT_FOUND, VALIDATION_ERROR, ApiError
from app.models import (
    AbsenceApproval,
    AbsenceEntitlement,
    AbsenceRequest,
    AbsenceRequestStatus,
    AbsenceType,
    ApprovalDecision,
    Employee,
    EmployeeStatus,
    Notification,
    SystemRole,
    Team,
)
from app.models.notification import ABSENCE_APPROVED, ABSENCE_REJECTED
from app.schemas.approval import ApproveRequest, RejectRequest
from app.services import capacity_service, team_service
from app.services.public_holidays import count_working_days, working_days_by_year
from app.services.absence_validation_service import (
    apply_approved_absence,
    validate_absence,
)

logger = logging.getLogger(__name__)


# ===================== helpers =====================

def _name(db: Session, employee_id: int | None) -> str | None:
    if employee_id is None:
        return None
    employee = db.get(Employee, employee_id)
    return f"{employee.first_name} {employee.last_name}" if employee else f"Employee #{employee_id}"


def working_days(start: date, end: date) -> int:
    """Hesse working days between start and end (both included)."""
    return count_working_days(start, end)


def _approver_lead_id(db: Session, requester: Employee) -> int | None:
    """Employee id of the Team Lead who decides this requester's requests, or None = HR Admin decides."""
    if team_service.team_led_by(db, requester.id) is not None:
        return None  # a Team Lead's own request goes to HR Admin
    if requester.team_id is None:
        return None
    team = db.get(Team, requester.team_id)
    if team is None or team.team_lead_employee_id is None:
        return None
    lead = db.get(Employee, team.team_lead_employee_id)
    if lead is None or lead.status != EmployeeStatus.ACTIVE:
        return None
    return lead.id


def may_decide(db: Session, user: CurrentUser, request: AbsenceRequest) -> bool:
    """True if this user is the approver of this request (ignores the request status)."""
    if user.employee_id == request.employee_id:
        return False  # nobody decides their own request
    requester = db.get(Employee, request.employee_id)
    if requester is None:
        return False
    # Member 2 (US-E08): some types (e.g. special leave) are always decided by HR Admin.
    absence_type = db.get(AbsenceType, request.absence_type_id)
    if absence_type is not None and absence_type.hr_only:
        return user.role == SystemRole.HR_ADMIN
    lead_id = _approver_lead_id(db, requester)
    if lead_id is None:
        return user.role == SystemRole.HR_ADMIN
    return user.role == SystemRole.TEAM_LEAD and user.employee_id == lead_id


def _get_request(db: Session, request_id: int, lock: bool = False) -> AbsenceRequest:
    stmt = select(AbsenceRequest).where(AbsenceRequest.id == request_id)
    if lock:
        stmt = stmt.with_for_update()  # PostgreSQL: a second decision waits, then sees the new status
    request = db.scalars(stmt).first()
    if request is None:
        raise ApiError(404, NOT_FOUND, "Absence request not found.")
    return request


def _decision_of(db: Session, request_id: int) -> AbsenceApproval | None:
    return db.scalars(
        select(AbsenceApproval)
        .where(AbsenceApproval.absence_request_id == request_id)
        .order_by(
            AbsenceApproval.decided_at.desc(),
            AbsenceApproval.id.desc(),
        )
    ).first()

def _pending_item(db: Session, request: AbsenceRequest) -> dict:
    requester = db.get(Employee, request.employee_id)
    team = db.get(Team, requester.team_id) if requester and requester.team_id else None
    absence_type = db.get(AbsenceType, request.absence_type_id)
    return {
        "id": request.id,
        "employee_id": request.employee_id,
        "employee_name": _name(db, request.employee_id),
        "team_id": team.id if team else None,
        "team_name": team.name if team else None,
        "absence_type_id": request.absence_type_id,
        "absence_type_name": absence_type.name if absence_type else f"Type #{request.absence_type_id}",
        "start_date": request.start_date,
        "end_date": request.end_date,
        "working_days": working_days(request.start_date, request.end_date),
        "substitute_employee_id": request.substitute_employee_id,
        "substitute_name": _name(db, request.substitute_employee_id),
        "employee_comment": request.employee_comment,
        "status": request.status,
        "created_at": request.created_at,
    }


def _decision_item(db: Session, approval: AbsenceApproval) -> dict:
    return {
        "id": approval.id,
        "absence_request_id": approval.absence_request_id,
        "decision": approval.decision,
        "approver_employee_id": approval.approver_employee_id,
        "approver_name": _name(db, approval.approver_employee_id),
        "rejection_reason": approval.rejection_reason,
        "approver_comment": approval.approver_comment,
        "previous_substitute_employee_id": approval.previous_substitute_employee_id,
        "final_substitute_employee_id": approval.final_substitute_employee_id,
        "decided_at": approval.decided_at,
    }


def _overlapping(db: Session, employee_id: int, start: date, end: date, statuses, exclude_id: int):
    return db.scalars(
        select(AbsenceRequest).where(
            AbsenceRequest.employee_id == employee_id,
            AbsenceRequest.status.in_(statuses),
            AbsenceRequest.start_date <= end,
            AbsenceRequest.end_date >= start,
            AbsenceRequest.id != exclude_id,
        )
    ).all()


# ===================== AP-01: pending list =====================

def list_pending(db: Session, user: CurrentUser) -> list[dict]:
    """Pending requests the caller may decide, oldest first (they have waited longest)."""
    stmt = select(AbsenceRequest).where(AbsenceRequest.status == AbsenceRequestStatus.PENDING)

    if user.role == SystemRole.TEAM_LEAD:
        team = team_service.team_led_by(db, user.employee_id)
        if team is None:
            return []  # promoted by HR, but has not created a team yet
        stmt = stmt.join(Employee, AbsenceRequest.employee_id == Employee.id).where(Employee.team_id == team.id)

    requests = db.scalars(stmt.order_by(AbsenceRequest.created_at, AbsenceRequest.id)).all()
    return [_pending_item(db, r) for r in requests if may_decide(db, user, r)]


# ===================== AP-02: review one request =====================

def _capacity_context(db: Session, request: AbsenceRequest, requester: Employee) -> list[dict] | None:
    """Team capacity per working day of the request: now, and if this request is approved too."""
    if requester.team_id is None:
        return None

    days = capacity_service.get_team_daily_capacity(db, requester.team_id, request.start_date, request.end_date)
    # An absence type that does not affect capacity (e.g. remote work) never changes the numbers
    absence_type = db.get(AbsenceType, request.absence_type_id)
    affects_capacity = absence_type is None or absence_type.affects_capacity
    # Days on which the requester is already counted as absent (only types that affect capacity)
    already_absent = [
        a for a in _overlapping(
            db, requester.id, request.start_date, request.end_date, [AbsenceRequestStatus.APPROVED], exclude_id=-1
        )
        if (t := db.get(AbsenceType, a.absence_type_id)) is None or t.affects_capacity
    ]

    result = []
    for day in days:
        d = day["date"]
        counted = (
            requester.status == EmployeeStatus.ACTIVE
            and requester.start_date <= d
            and (requester.end_date is None or requester.end_date >= d)
            and not any(a.start_date <= d <= a.end_date for a in already_absent)
        )
        extra = requester.working_time_share if counted and affects_capacity else Decimal("0.00")
        if_approved = day["available_fte"] - extra
        result.append({
            "date": d,
            "min_required_fte": day["min_required_fte"],
            "available_fte": day["available_fte"],
            "available_if_approved_fte": if_approved,
            "below_minimum_if_approved": if_approved < day["min_required_fte"],
        })
    return result


def _entitlement_context(db: Session, request: AbsenceRequest) -> dict:
    """Remaining leave of the requester per leave period touched by the request (AP-02)."""
    absence_type = db.get(AbsenceType, request.absence_type_id)
    if absence_type is None or not absence_type.deducts_entitlement:
        return {"deducts_entitlement": False, "periods": []}

    pending = request.status == AbsenceRequestStatus.PENDING
    periods = []
    for year, days in sorted(working_days_by_year(request.start_date, request.end_date).items()):
        entitlement = db.scalars(select(AbsenceEntitlement).where(
            AbsenceEntitlement.employee_id == request.employee_id,
            AbsenceEntitlement.absence_type_id == request.absence_type_id,
            AbsenceEntitlement.leave_period == year,
        )).first()
        remaining = None
        if entitlement is not None:
            remaining = entitlement.allocated_amount + entitlement.carried_over_amount - entitlement.used_amount
        periods.append({
            "leave_period": year,
            "working_days": days,
            "remaining_fte_days": remaining,
            "remaining_after_approval": remaining - days if pending and remaining is not None else None,
            "sufficient": (remaining is not None and Decimal(days) <= remaining) if pending else None,
        })
    return {"deducts_entitlement": True, "periods": periods}


def _validation_result(db: Session, request: AbsenceRequest) -> dict | None:
    """The submission checks again, as of now (what approving would run). None once decided."""
    if request.status != AbsenceRequestStatus.PENDING:
        return None
    try:
        validate_absence(db, request.employee_id, request.absence_type_id, request.start_date, request.end_date)
    except ApiError as error:
        return {"valid": False, "code": error.code, "message": error.message}
    return {"valid": True, "code": None, "message": None}


def _substitute_options(db: Session, request: AbsenceRequest, requester: Employee) -> list[dict]:
    """Active colleagues of the requester's team, with their availability in the requested period."""
    if requester.team_id is None:
        return []
    colleagues = db.scalars(
        select(Employee)
        .where(
            Employee.team_id == requester.team_id,
            Employee.status == EmployeeStatus.ACTIVE,
            Employee.id != requester.id,
        )
        .order_by(Employee.last_name, Employee.first_name, Employee.id)
    ).all()

    options = []
    for c in colleagues:
        approved = _overlapping(db, c.id, request.start_date, request.end_date,
                                [AbsenceRequestStatus.APPROVED], exclude_id=request.id)
        pending = _overlapping(db, c.id, request.start_date, request.end_date,
                               [AbsenceRequestStatus.PENDING], exclude_id=request.id)
        options.append({
            "employee_id": c.id,
            "name": f"{c.first_name} {c.last_name}",
            "available": not approved,
            "has_pending_absence": bool(pending),
        })
    return options


def get_detail(db: Session, user: CurrentUser, request_id: int) -> dict:
    """The request with approval, substitute and capacity review context."""
    request = _get_request(db, request_id)
    decision = _decision_of(db, request.id)

    allowed = may_decide(db, user, request) or (
        decision is not None and decision.approver_employee_id == user.employee_id
    )
    if not allowed:
        raise ApiError(403, FORBIDDEN, "You are not the approver of this request.")

    requester = db.get(Employee, request.employee_id)
    absence_type = db.get(AbsenceType, request.absence_type_id)
    item = _pending_item(db, request)
    substitute_available = None
    if request.substitute_employee_id is not None:
        substitute_available = not _overlapping(
            db, request.substitute_employee_id, request.start_date, request.end_date,
            [AbsenceRequestStatus.APPROVED], exclude_id=request.id,
        )
    item.update({
        "requires_substitute": bool(absence_type and absence_type.requires_substitute),
        "substitute_available": substitute_available,
        "can_decide": request.status == AbsenceRequestStatus.PENDING and may_decide(db, user, request),
        "decision": _decision_item(db, decision) if decision else None,
        "capacity": _capacity_context(db, request, requester),
        "entitlement": _entitlement_context(db, request),
        "validation": _validation_result(db, request),
        "substitute_options": _substitute_options(db, request, requester),
    })
    return item


# ===================== AP-03 / AP-04: decide =====================

def _load_for_decision(db: Session, user: CurrentUser, request_id: int) -> AbsenceRequest:
    request = _get_request(db, request_id, lock=True)
    if user.employee_id == request.employee_id:
        raise ApiError(403, FORBIDDEN, "You cannot decide your own absence request.")
    if not may_decide(db, user, request):
        raise ApiError(403, FORBIDDEN, "You are not the approver of this request.")
    if request.status != AbsenceRequestStatus.PENDING:
        raise ApiError(409, INVALID_STATUS,
                       f"This request is {request.status.value.lower()} and cannot be decided any more.")
    return request


def _check_substitute(db: Session, request: AbsenceRequest, substitute_id: int) -> None:
    """AP-04: same rules as on submission (Member 1), plus: not absent in the period."""
    if substitute_id == request.employee_id:
        raise ApiError(400, VALIDATION_ERROR, "An employee cannot be their own substitute.")
    substitute = db.get(Employee, substitute_id)
    if substitute is None or substitute.status != EmployeeStatus.ACTIVE:
        raise ApiError(400, VALIDATION_ERROR, "Selected substitute employee does not exist or is inactive.")
    requester = db.get(Employee, request.employee_id)
    if requester is None or substitute.team_id != requester.team_id:
        raise ApiError(400, VALIDATION_ERROR, "Substitute employee must belong to the same team.")
    if _overlapping(db, substitute_id, request.start_date, request.end_date,
                    [AbsenceRequestStatus.APPROVED], exclude_id=request.id):
        raise ApiError(400, VALIDATION_ERROR, "The substitute is absent during the requested period.")


def _save_decision(db: Session, approval: AbsenceApproval) -> AbsenceApproval:
    db.add(approval)
    try:
        db.commit()
    except IntegrityError:
        # Unique absence_request_id: another decision was saved at the same moment
        db.rollback()
        raise ApiError(409, INVALID_STATUS, "This request has already been decided.")
    db.refresh(approval)
    return approval


def _queue_notification(db: Session, request: AbsenceRequest, decision: ApprovalDecision) -> None:
    """AP-05: in-app notification for the requester (channel agreed for the MVP: in-app + log).

    Added to the session, so it is saved together with the decision, or not at all.
    Privacy: status and dates only. Never the absence type, comment or rejection reason.
    """
    approved = decision == ApprovalDecision.APPROVED
    period = f"{request.start_date.strftime('%d.%m.%Y')} – {request.end_date.strftime('%d.%m.%Y')}"
    db.add(Notification(
        employee_id=request.employee_id,
        notification_type=ABSENCE_APPROVED if approved else ABSENCE_REJECTED,
        absence_request_id=request.id,
        message=f"Your absence request for {period} was {'approved' if approved else 'rejected'}.",
        start_date=request.start_date,
        end_date=request.end_date,
    ))
    logger.info("Absence request %s of employee %s was %s.", request.id, request.employee_id, decision.value.lower())


# ===================== AP-05: notifications =====================

def list_notifications(db: Session, user: CurrentUser, unread_only: bool = False) -> list[Notification]:
    """The caller's own notifications, newest first."""
    stmt = select(Notification).where(Notification.employee_id == user.employee_id)
    if unread_only:
        stmt = stmt.where(Notification.read_at.is_(None))
    return list(db.scalars(stmt.order_by(Notification.created_at.desc(), Notification.id.desc())))


def mark_notification_read(db: Session, user: CurrentUser, notification_id: int) -> Notification:
    """Mark one of the caller's notifications as read. Someone else's notification is a 404."""
    notification = db.get(Notification, notification_id)
    if notification is None or notification.employee_id != user.employee_id:
        raise ApiError(404, NOT_FOUND, "Notification not found.")
    if notification.read_at is None:
        notification.read_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(notification)
    return notification


def approve(db: Session, user: CurrentUser, request_id: int, data: ApproveRequest | None) -> dict:
    data = data or ApproveRequest()
    request = _load_for_decision(db, user, request_id)

    previous = request.substitute_employee_id
    final = previous
    if "substitute_employee_id" in data.model_fields_set:
        final = data.substitute_employee_id
    if final is not None:
        # Also when kept: the requested substitute may be absent or have changed team since submission
        _check_substitute(db, request, final)

    absence_type = db.get(AbsenceType, request.absence_type_id)
    if absence_type is not None and absence_type.requires_substitute and final is None:
        raise ApiError(400, VALIDATION_ERROR, "A substitute employee is required for this absence type.")
    # Revalidate before approval: entitlement and blackout conditions may have changed.
    validate_absence(
        db=db,
        employee_id=request.employee_id,
        absence_type_id=request.absence_type_id,
        start_date=request.start_date,
        end_date=request.end_date,
        lock_entitlements=True,
    )

    request.substitute_employee_id = final
    request.status = AbsenceRequestStatus.APPROVED
    # Deduct entitlement for the approved absence.
    apply_approved_absence(
        db=db,
        employee_id=request.employee_id,
        absence_type_id=request.absence_type_id,
        start_date=request.start_date,
        end_date=request.end_date,
    )
    _queue_notification(db, request, ApprovalDecision.APPROVED)
    approval = _save_decision(db, AbsenceApproval(
        absence_request_id=request.id,
        approver_employee_id=user.employee_id,
        decision=ApprovalDecision.APPROVED,
        approver_comment=data.comment,
        previous_substitute_employee_id=previous,
        final_substitute_employee_id=final,
    ))
    return _decision_item(db, approval)


def reject(db: Session, user: CurrentUser, request_id: int, data: RejectRequest) -> dict:
    request = _load_for_decision(db, user, request_id)

    request.status = AbsenceRequestStatus.REJECTED
    _queue_notification(db, request, ApprovalDecision.REJECTED)
    approval = _save_decision(db, AbsenceApproval(
        absence_request_id=request.id,
        approver_employee_id=user.employee_id,
        decision=ApprovalDecision.REJECTED,
        rejection_reason=data.reason,
        previous_substitute_employee_id=request.substitute_employee_id,
        final_substitute_employee_id=request.substitute_employee_id,
    ))
    return _decision_item(db, approval)


# ===================== AP-05: history =====================

def list_history(db: Session, user: CurrentUser) -> list[dict]:
    """Recorded decisions, newest first.

    Employee: decisions on their own requests (this is how they see the result and the reason).
    Team Lead: decisions they made, and decisions on requests of their current team (incl. their own).
    HR Admin: all decisions.
    """
    stmt = (
        select(AbsenceApproval, AbsenceRequest)
        .join(AbsenceRequest, AbsenceApproval.absence_request_id == AbsenceRequest.id)
        .join(Employee, AbsenceRequest.employee_id == Employee.id)
    )
    if user.role == SystemRole.EMPLOYEE:
        stmt = stmt.where(AbsenceRequest.employee_id == user.employee_id)
    elif user.role == SystemRole.TEAM_LEAD:
        team = team_service.team_led_by(db, user.employee_id)
        conditions = [
            AbsenceApproval.approver_employee_id == user.employee_id,
            AbsenceRequest.employee_id == user.employee_id,
        ]
        if team is not None:
            conditions.append(Employee.team_id == team.id)
        stmt = stmt.where(or_(*conditions))

    rows = db.execute(stmt.order_by(AbsenceApproval.decided_at.desc(), AbsenceApproval.id.desc())).all()

    result = []
    for approval, request in rows:
        absence_type = db.get(AbsenceType, request.absence_type_id)
        item = _decision_item(db, approval)
        item.update({
            "employee_id": request.employee_id,
            "employee_name": _name(db, request.employee_id),
            "absence_type_name": absence_type.name if absence_type else f"Type #{request.absence_type_id}",
            "start_date": request.start_date,
            "end_date": request.end_date,
            "status": request.status,
        })
        result.append(item)
    return result
