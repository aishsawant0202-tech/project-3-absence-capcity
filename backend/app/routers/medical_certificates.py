"""Doctor's notes (eAU) for sick leave (Member 2, US-E11)."""

from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, get_current_user, require_role
from app.models import SystemRole
from app.schemas.medical_certificate import (
    MedicalCertificateConfirm,
    MedicalCertificateItem,
    MedicalCertificateStatus,
    MedicalCertificateUpload,
)
from app.services import medical_certificate_service


router = APIRouter(prefix="/api/v1/medical-certificates", tags=["Doctor's Notes"])


@router.get(
    "/my",
    response_model=list[MedicalCertificateItem],
    summary="My absences that need a doctor's note (any logged-in user)",
)
def list_mine(
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return medical_certificate_service.list_required(db, employee_id=user.employee_id)


@router.get(
    "",
    response_model=list[MedicalCertificateItem],
    summary="Absences that need a doctor's note (HR Admin only)",
    description="Sick leave longer than the limit of its absence type (German law: more than 3 calendar days). "
                "`onlyMissing=true` shows only the ones without a confirmed eAU.",
)
def list_required(
    only_missing: bool = Query(default=False, alias="onlyMissing"),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(SystemRole.HR_ADMIN)),
):
    return medical_certificate_service.list_required(db, only_missing=only_missing)


@router.post(
    "/{absence_request_id}/confirm",
    response_model=MedicalCertificateItem,
    status_code=status.HTTP_201_CREATED,
    summary="Confirm that the eAU was received (HR Admin only)",
    description="400 NOT_REQUIRED if this absence needs no note, 409 ALREADY_CONFIRMED if it was confirmed before.",
)
def confirm(
    absence_request_id: int,
    data: MedicalCertificateConfirm,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(SystemRole.HR_ADMIN)),
):
    return medical_certificate_service.confirm(db, user, absence_request_id, data)



@router.post(
    "/{absence_request_id}/file",
    response_model=MedicalCertificateItem,
    status_code=status.HTTP_201_CREATED,
    summary="Upload my doctor's note (the employee of the absence)",
    description="PDF, JPG or PNG, max 5 MB, sent as base64. A new upload replaces the old one "
                "until HR Admin has confirmed it.",
)
def upload_file(
    absence_request_id: int,
    data: MedicalCertificateUpload,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return medical_certificate_service.upload(db, user, absence_request_id, data)


@router.get(
    "/{absence_request_id}/file",
    summary="Download the doctor's note (HR Admin or the employee, never the Team Lead)",
    response_class=Response,
)
def download_file(
    absence_request_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    file = medical_certificate_service.get_file(db, user, absence_request_id)
    # Headers must be plain ASCII: a simple name, plus the real name (e.g. with umlauts) encoded.
    ascii_name = file.file_name.encode("ascii", "ignore").decode().replace('"', "") or "doctors-note"
    return Response(
        content=file.data,
        media_type=file.content_type,
        headers={
            "Content-Disposition": f'inline; filename="{ascii_name}"; filename*=UTF-8\'\'{quote(file.file_name)}'
        },
    )


@router.get(
    "/{absence_request_id}/status",
    response_model=MedicalCertificateStatus,
    summary="Doctor's note status, without the file (employee, HR Admin, Team Lead of the employee)",
)
def get_status(
    absence_request_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return medical_certificate_service.get_status(db, user, absence_request_id)
