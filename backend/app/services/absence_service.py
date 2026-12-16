from sqlalchemy.orm import Session

from app.errors import ApiError, NOT_FOUND, VALIDATION_ERROR
from app.models import (
    AbsenceRequest,
    AbsenceRequestStatus,
    AbsenceType,
    Employee,
    EmployeeStatus,
)
from app.schemas.absence import AbsenceRequestCreate, AbsenceRequestUpdate
from app.services.absence_validation_service import validate_absence


def check_absence_overlap(
    db: Session,
    employee_id: int,
    start_date,
    end_date,
    exclude_request_id: int | None = None,
) -> None:
    """Reject dates that overlap an existing pending or approved request."""

    query = db.query(AbsenceRequest).filter(
        AbsenceRequest.employee_id == employee_id,
        AbsenceRequest.status.in_([
            AbsenceRequestStatus.PENDING,
            AbsenceRequestStatus.APPROVED,
        ]),
        AbsenceRequest.start_date <= end_date,
        AbsenceRequest.end_date >= start_date,
    )

    # Exclude the current request when editing.
    if exclude_request_id is not None:
        query = query.filter(
            AbsenceRequest.id != exclude_request_id
        )

    if query.first() is not None:
        raise ApiError(
            409,
            VALIDATION_ERROR,
            "This absence period overlaps with an existing pending or approved request.",
        )


def create_absence_request(
    db: Session,
    employee_id: int,
    data: AbsenceRequestCreate,
) -> AbsenceRequest:
    """Create a new absence request for the authenticated employee."""

    # 1. Check whether the employee exists and is active.
    employee = db.get(Employee, employee_id)

    if employee is None or employee.status != EmployeeStatus.ACTIVE:
        raise ApiError(
            404,
            NOT_FOUND,
            "Active employee not found.",
        )

    # 2. Check whether the selected absence type exists.
    absence_type = db.get(AbsenceType, data.absence_type_id)

    if absence_type is None or not absence_type.is_active:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "Selected absence type does not exist or is inactive.",
        )

    # 3. Check whether a substitute is required.
    if absence_type.requires_substitute and data.substitute_employee_id is None:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "A substitute employee is required for this absence type.",
        )

    

    # 4. Validate the selected substitute, if provided.
    if data.substitute_employee_id is not None:
        if data.substitute_employee_id == employee_id:
            raise ApiError(
                400,
                VALIDATION_ERROR,
                "An employee cannot be their own substitute.",
            )

        substitute = db.get(Employee, data.substitute_employee_id)

        if substitute is None or substitute.status != EmployeeStatus.ACTIVE:
            raise ApiError(
                400,
                VALIDATION_ERROR,
                "Selected substitute employee does not exist or is inactive.",
            )

        if substitute.team_id != employee.team_id:
            raise ApiError(
                400,
                VALIDATION_ERROR,
                "Substitute employee must belong to the same team.",
            )

    # 5. Prevent overlapping pending or approved requests.
    check_absence_overlap(
        db=db,
        employee_id=employee_id,
        start_date=data.start_date,
        end_date=data.end_date,
    )

    # 6. Validate blackout periods, working days and entitlement.
    validate_absence(
        db=db,
        employee_id=employee_id,
        absence_type_id=data.absence_type_id,
        start_date=data.start_date,
        end_date=data.end_date,
    )

    # 7. Create the request with PENDING status.
    absence_request = AbsenceRequest(
        employee_id=employee_id,
        absence_type_id=data.absence_type_id,
        substitute_employee_id=data.substitute_employee_id,
        start_date=data.start_date,
        end_date=data.end_date,
        employee_comment=data.employee_comment,
        status=AbsenceRequestStatus.PENDING,
    )

    # 6. Save the request.
    db.add(absence_request)
    db.commit()
    db.refresh(absence_request)

    return absence_request

def list_my_absence_requests(
    db: Session,
    employee_id: int,
) -> list[AbsenceRequest]:
    """Return all absence requests belonging to the employee."""

    absence_requests = db.query(AbsenceRequest).filter(
        AbsenceRequest.employee_id == employee_id
    ).order_by(
        AbsenceRequest.created_at.desc()
    ).all()

    return absence_requests


def get_absence_request(
    db: Session,
    employee_id: int,
    absence_request_id: int,
) -> AbsenceRequest:
    """Get one absence request belonging to the employee."""

    absence_request = db.query(AbsenceRequest).filter(
        AbsenceRequest.id == absence_request_id,
        AbsenceRequest.employee_id == employee_id,
    ).first()

    if absence_request is None:
        raise ApiError(
            404,
            NOT_FOUND,
            "Absence request not found.",
        )

    return absence_request

def update_absence_request(
    db: Session,
    employee_id: int,
    absence_request_id: int,
    data: AbsenceRequestUpdate,
) -> AbsenceRequest:
    """Update an employee's pending absence request."""

    absence_request = get_absence_request(
        db,
        employee_id,
        absence_request_id,
    )

    requesting_employee = db.get(Employee, employee_id)
    
    if requesting_employee is None or requesting_employee.status != EmployeeStatus.ACTIVE:
        raise ApiError(
            404,
            NOT_FOUND,
            "Active employee not found.",
        )

    # Only pending requests can be updated.
    if absence_request.status != AbsenceRequestStatus.PENDING:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "Only pending absence requests can be updated.",
        )

    # Get only the fields supplied by the employee.
    update_data = data.model_dump(exclude_unset=True)

    # Determine the final absence type.
    absence_type_id = update_data.get(
        "absence_type_id",
        absence_request.absence_type_id,
    )

    absence_type = db.get(AbsenceType, absence_type_id)

    if absence_type is None or not absence_type.is_active:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "Selected absence type does not exist or is inactive.",
        )

    
    # Determine the final substitute.
    substitute_employee_id = update_data.get(
        "substitute_employee_id",
        absence_request.substitute_employee_id,
    )

    if absence_type.requires_substitute and substitute_employee_id is None:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "A substitute employee is required for this absence type.",
        )

    if substitute_employee_id is not None:
        if substitute_employee_id == employee_id:
            raise ApiError(
                400,
                VALIDATION_ERROR,
                "An employee cannot be their own substitute.",
            )

        substitute = db.get(Employee, substitute_employee_id)

        if substitute is None or substitute.status != EmployeeStatus.ACTIVE:
            raise ApiError(
                400,
                VALIDATION_ERROR,
                "Selected substitute employee does not exist or is inactive.",
            )

        if substitute.team_id != requesting_employee.team_id:
            raise ApiError(
                400,
                VALIDATION_ERROR,
                "Substitute employee must belong to the same team.",
            )

    # Validate the final date range, including unchanged dates.
    final_start_date = update_data.get(
        "start_date",
        absence_request.start_date,
    )

    final_end_date = update_data.get(
        "end_date",
        absence_request.end_date,
    )

    if final_end_date < final_start_date:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "End date must not be before start date.",
        )

    # Prevent overlapping requests, excluding the current request.
    check_absence_overlap(
        db=db,
        employee_id=employee_id,
        start_date=final_start_date,
        end_date=final_end_date,
        exclude_request_id=absence_request_id,
    )


    # Validate the final request, including unchanged fields.
    validate_absence(
        db=db,
        employee_id=employee_id,
        absence_type_id=absence_type_id,
        start_date=final_start_date,
        end_date=final_end_date,
    )

    # Apply the supplied changes.
    for field, value in update_data.items():
        setattr(absence_request, field, value)

    db.commit()
    db.refresh(absence_request)

    return absence_request


def cancel_absence_request(
    db: Session,
    employee_id: int,
    absence_request_id: int,
) -> AbsenceRequest:
    """Cancel an employee's pending absence request."""

    absence_request = get_absence_request(
        db,
        employee_id,
        absence_request_id,
    )

    # Only pending requests can be cancelled.
    if absence_request.status != AbsenceRequestStatus.PENDING:
        raise ApiError(
            400,
            VALIDATION_ERROR,
            "Only pending absence requests can be cancelled.",
        )

    # Change status instead of deleting the record.
    absence_request.status = AbsenceRequestStatus.CANCELLED

    db.commit()
    db.refresh(absence_request)

    return absence_request


def list_active_absence_types(db: Session) -> list[AbsenceType]:
    """Return all active absence types."""

    return db.query(AbsenceType).filter(
        AbsenceType.is_active.is_(True)
    ).order_by(
        AbsenceType.name
    ).all()