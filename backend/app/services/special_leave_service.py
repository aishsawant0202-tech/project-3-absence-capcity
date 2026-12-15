"""Business logic for special leave (Member 2, US-E08).

HR Admin grants special leave directly. It is saved as an absence request that is
already APPROVED (Member 1's table) plus an approval row (Member 3's table), so it
shows up in the team calendar and capacity like any other approved absence.
Special leave never uses the annual entitlement.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import CurrentUser
from app.errors import ApiError, NOT_FOUND, VALIDATION_ERROR
from app.models import AbsenceType, Employee, EmployeeStatus
from app.models.absence_approval import AbsenceApproval, ApprovalDecision
from app.models.absence_request import AbsenceRequest, AbsenceRequestStatus
from app.schemas.special_leave import SpecialLeaveCreate, SpecialLeaveRead
from app.services.public_holidays import count_working_days

ABSENCE_OVERLAP = "ABSENCE_OVERLAP"
NO_WORKING_DAYS = "NO_WORKING_DAYS"


def _find_overlap(db: Session, data: SpecialLeaveCreate) -> AbsenceRequest | None:
    """An open or approved absence of the same employee that touches these dates."""
    query = select(AbsenceRequest).where(
        AbsenceRequest.employee_id == data.employee_id,
        AbsenceRequest.status.in_(
            [AbsenceRequestStatus.PENDING, AbsenceRequestStatus.APPROVED]
        ),
        AbsenceRequest.start_date <= data.end_date,
        AbsenceRequest.end_date >= data.start_date,
    )
    return db.scalars(query).first()


def grant_special_leave(
    db: Session, user: CurrentUser, data: SpecialLeaveCreate
) -> SpecialLeaveRead:
    """Create an approved absence for special leave, without using entitlement."""

    # 1. The employee must exist and be active.
    employee = db.get(Employee, data.employee_id)
    if employee is None or employee.status != EmployeeStatus.ACTIVE:
        raise ApiError(404, NOT_FOUND, "Active employee not found.")

    # 2. The absence type must be active and must NOT use the entitlement.
    absence_type = db.get(AbsenceType, data.absence_type_id)
    if absence_type is None or not absence_type.is_active:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "Selected absence type does not exist or is inactive.",
        )
    if absence_type.deducts_entitlement:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "This absence type uses the entitlement. Choose a special leave type.",
        )

    # 3. At least one working day (weekends and Hesse holidays do not count).
    working_days = count_working_days(data.start_date, data.end_date)
    if working_days == 0:
        raise ApiError(
            400,
            NO_WORKING_DAYS,
            "The selected period has no working days.",
        )

    # 4. The employee cannot be absent twice on the same day.
    overlap = _find_overlap(db, data)
    if overlap is not None:
        raise ApiError(
            409,
            ABSENCE_OVERLAP,
            f"The employee already has an absence from {overlap.start_date} "
            f"to {overlap.end_date} (request {overlap.id}).",
        )

    # 5. Save as an approved absence request, plus the approval by HR.
    request = AbsenceRequest(
        employee_id=data.employee_id,
        absence_type_id=data.absence_type_id,
        start_date=data.start_date,
        end_date=data.end_date,
        employee_comment=data.reason,
        status=AbsenceRequestStatus.APPROVED,
    )
    db.add(request)
    db.flush()  # gives request.id

    db.add(
        AbsenceApproval(
            absence_request_id=request.id,
            approver_employee_id=user.employee_id,
            decision=ApprovalDecision.APPROVED,
            approver_comment=f"Special leave granted by HR: {data.reason}",
        )
    )
    db.commit()
    db.refresh(request)

    return SpecialLeaveRead(
        absence_request_id=request.id,
        employee_id=request.employee_id,
        absence_type_id=request.absence_type_id,
        start_date=request.start_date,
        end_date=request.end_date,
        working_days=working_days,
        reason=data.reason,
        status=request.status.value,
    )
