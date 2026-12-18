"""Schemas for doctor's notes (eAU) of sick leave (Member 2, US-E11)."""

from datetime import date, datetime

from pydantic import Field, field_validator

from app.schemas.team import CamelModel


class MedicalCertificateConfirm(CamelModel):
    """HR Admin confirms that the eAU was received. The note is optional."""

    note: str | None = Field(default=None, max_length=500)

    @field_validator("note")
    @classmethod
    def clean_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class MedicalCertificateItem(CamelModel):
    """One absence that needs a doctor's note, with its status."""

    absence_request_id: int
    employee_id: int
    absence_type_id: int
    start_date: date
    end_date: date
    calendar_days: int
    needed_after_days: int
    request_status: str
    received: bool
    file_uploaded: bool = False
    file_name: str | None = None
    confirmed_by_employee_id: int | None = None
    confirmed_at: datetime | None = None
    note: str | None = None


# ===================== Upload by the employee =====================

class MedicalCertificateUpload(CamelModel):
    """The employee uploads the doctor's note. The file is sent as base64 text."""

    file_name: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=1, max_length=100)
    data_base64: str = Field(min_length=1)


class MedicalCertificateStatus(CamelModel):
    """What the Team Lead (and the employee) may see: only the status, never the file."""

    absence_request_id: int
    needed: bool
    file_uploaded: bool
    received: bool  # confirmed by HR Admin
