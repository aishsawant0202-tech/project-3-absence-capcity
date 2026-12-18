"""Doctor's notes (eAU) for sick leave (Member 2, US-E11).

Rule (German law, EFZG section 5): a sick leave that lasts MORE than N calendar days
(N = medical_certificate_after_days of the absence type, usually 3) needs a doctor's note.
Weekends and public holidays count, because the law counts calendar days.
HR Admin gets the eAU from the health insurance and confirms it here.
Privately insured employees upload their paper note instead. Health data (GDPR art. 9):
only the employee and HR Admin download the file; the Team Lead sees only the status.
"""

import base64
import binascii

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import CurrentUser
from app.errors import ApiError, NOT_FOUND
from app.models import (
    AbsenceRequest,
    AbsenceRequestStatus,
    AbsenceType,
    Employee,
    MedicalCertificate,
    MedicalCertificateFile,
    SystemRole,
)
from app.schemas.medical_certificate import (
    MedicalCertificateConfirm,
    MedicalCertificateItem,
    MedicalCertificateStatus,
    MedicalCertificateUpload,
)
from app.services import team_service

NOT_REQUIRED = "NOT_REQUIRED"
ALREADY_CONFIRMED = "ALREADY_CONFIRMED"
FORBIDDEN = "FORBIDDEN"
INVALID_FILE = "INVALID_FILE"

ALLOWED_FILE_TYPES = {"application/pdf", "image/jpeg", "image/png"}
MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB

# Cancelled or rejected requests need no note.
_OPEN_STATUSES = [AbsenceRequestStatus.PENDING, AbsenceRequestStatus.APPROVED]


def calendar_days(request: AbsenceRequest) -> int:
    return (request.end_date - request.start_date).days + 1


def needs_certificate(request: AbsenceRequest, absence_type: AbsenceType) -> bool:
    limit = absence_type.medical_certificate_after_days
    return limit is not None and calendar_days(request) > limit


def _item(
    r: AbsenceRequest, t: AbsenceType, c: MedicalCertificate | None, file_name: str | None = None
) -> MedicalCertificateItem:
    return MedicalCertificateItem(
        absence_request_id=r.id,
        employee_id=r.employee_id,
        absence_type_id=r.absence_type_id,
        start_date=r.start_date,
        end_date=r.end_date,
        calendar_days=calendar_days(r),
        needed_after_days=t.medical_certificate_after_days,
        request_status=r.status.value,
        received=c is not None,
        file_uploaded=file_name is not None,
        file_name=file_name,
        confirmed_by_employee_id=c.confirmed_by_employee_id if c else None,
        confirmed_at=c.confirmed_at if c else None,
        note=c.note if c else None,
    )


def _file_names(db: Session) -> dict[int, str]:
    """absence_request_id -> uploaded file name (without loading the file itself)."""
    rows = db.execute(select(MedicalCertificateFile.absence_request_id, MedicalCertificateFile.file_name)).all()
    return {request_id: name for request_id, name in rows}


def list_required(
    db: Session, only_missing: bool = False, employee_id: int | None = None
) -> list[MedicalCertificateItem]:
    """All open absences that need a doctor's note, newest first. Optionally of one employee."""
    query = (
        select(AbsenceRequest, AbsenceType, MedicalCertificate)
        .join(AbsenceType, AbsenceType.id == AbsenceRequest.absence_type_id)
        .outerjoin(MedicalCertificate, MedicalCertificate.absence_request_id == AbsenceRequest.id)
        .where(
            AbsenceType.medical_certificate_after_days.is_not(None),
            AbsenceRequest.status.in_(_OPEN_STATUSES),
        )
        .order_by(AbsenceRequest.start_date.desc(), AbsenceRequest.id.desc())
    )
    if employee_id is not None:
        query = query.where(AbsenceRequest.employee_id == employee_id)
    rows = db.execute(query).all()

    files = _file_names(db)
    items = [_item(r, t, c, files.get(r.id)) for r, t, c in rows if needs_certificate(r, t)]
    if only_missing:
        items = [i for i in items if not i.received]
    return items


def confirm(
    db: Session, user: CurrentUser, absence_request_id: int, data: MedicalCertificateConfirm
) -> MedicalCertificateItem:
    """HR Admin confirms that the eAU of this absence was received."""
    request = db.get(AbsenceRequest, absence_request_id)
    if request is None:
        raise ApiError(404, NOT_FOUND, "Absence request not found.")

    absence_type = db.get(AbsenceType, request.absence_type_id)
    if not needs_certificate(request, absence_type):
        raise ApiError(400, NOT_REQUIRED, "This absence does not need a doctor's note.")

    existing = db.scalar(
        select(MedicalCertificate).where(MedicalCertificate.absence_request_id == request.id)
    )
    if existing is not None:
        raise ApiError(409, ALREADY_CONFIRMED, "The doctor's note was already confirmed.")

    certificate = MedicalCertificate(
        absence_request_id=request.id,
        confirmed_by_employee_id=user.employee_id,
        note=data.note,
    )
    db.add(certificate)
    db.commit()
    db.refresh(certificate)
    return _item(request, absence_type, certificate, _file_names(db).get(request.id))


# ===================== Upload by the employee, status for the Team Lead =====================

def _get_request(db: Session, absence_request_id: int) -> tuple[AbsenceRequest, AbsenceType]:
    request = db.get(AbsenceRequest, absence_request_id)
    if request is None:
        raise ApiError(404, NOT_FOUND, "Absence request not found.")
    return request, db.get(AbsenceType, request.absence_type_id)


def _is_lead_of(db: Session, user: CurrentUser, employee_id: int) -> bool:
    if user.role != SystemRole.TEAM_LEAD:
        return False
    team = team_service.team_led_by(db, user.employee_id)
    employee = db.get(Employee, employee_id)
    return team is not None and employee is not None and employee.team_id == team.id


def upload(
    db: Session, user: CurrentUser, absence_request_id: int, data: MedicalCertificateUpload
) -> MedicalCertificateItem:
    """The employee uploads the doctor's note for their own sick leave (PDF, JPG or PNG, max 5 MB)."""
    request, absence_type = _get_request(db, absence_request_id)
    if request.employee_id != user.employee_id:
        raise ApiError(403, FORBIDDEN, "You can only upload a doctor's note for your own absence.")
    if absence_type.medical_certificate_after_days is None or request.status not in _OPEN_STATUSES:
        raise ApiError(400, NOT_REQUIRED, "This absence does not need a doctor's note.")
    if db.scalar(select(MedicalCertificate.id).where(MedicalCertificate.absence_request_id == request.id)):
        raise ApiError(409, ALREADY_CONFIRMED, "HR Admin has already confirmed the doctor's note.")

    if data.content_type not in ALLOWED_FILE_TYPES:
        raise ApiError(400, INVALID_FILE, "Only PDF, JPG or PNG files are allowed.")
    try:
        content = base64.b64decode(data.data_base64, validate=True)
    except (binascii.Error, ValueError):
        raise ApiError(400, INVALID_FILE, "The file could not be read.") from None
    if not content:
        raise ApiError(400, INVALID_FILE, "The file is empty.")
    if len(content) > MAX_FILE_BYTES:
        raise ApiError(400, INVALID_FILE, "The file is larger than 5 MB.")

    # A new upload replaces the old one (until HR Admin has confirmed it).
    existing = db.scalar(
        select(MedicalCertificateFile).where(MedicalCertificateFile.absence_request_id == request.id)
    )
    if existing is not None:
        db.delete(existing)
        db.flush()
    db.add(
        MedicalCertificateFile(
            absence_request_id=request.id,
            file_name=data.file_name.strip()[:255],
            content_type=data.content_type,
            size_bytes=len(content),
            data=content,
            uploaded_by_employee_id=user.employee_id,
        )
    )
    db.commit()
    return _item(request, absence_type, None, data.file_name.strip()[:255])


def get_file(db: Session, user: CurrentUser, absence_request_id: int) -> MedicalCertificateFile:
    """Download the note: HR Admin or the employee. Never the Team Lead (health data)."""
    request, _ = _get_request(db, absence_request_id)
    if user.role != SystemRole.HR_ADMIN and user.employee_id != request.employee_id:
        raise ApiError(403, FORBIDDEN, "Only HR Admin and the employee can open a doctor's note.")
    file = db.scalar(
        select(MedicalCertificateFile).where(MedicalCertificateFile.absence_request_id == request.id)
    )
    if file is None:
        raise ApiError(404, NOT_FOUND, "No doctor's note was uploaded.")
    return file


def get_status(db: Session, user: CurrentUser, absence_request_id: int) -> MedicalCertificateStatus:
    """Status only (no file): for the employee, HR Admin and the Team Lead of the employee."""
    request, absence_type = _get_request(db, absence_request_id)
    allowed = (
        user.role == SystemRole.HR_ADMIN
        or user.employee_id == request.employee_id
        or _is_lead_of(db, user, request.employee_id)
    )
    if not allowed:
        raise ApiError(403, FORBIDDEN, "You cannot see this absence.")
    return MedicalCertificateStatus(
        absence_request_id=request.id,
        needed=needs_certificate(request, absence_type),
        file_uploaded=request.id in _file_names(db),
        received=db.scalar(
            select(MedicalCertificate.id).where(MedicalCertificate.absence_request_id == request.id)
        )
        is not None,
    )
