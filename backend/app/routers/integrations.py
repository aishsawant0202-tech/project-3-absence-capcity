"""Endpoints other groups call. They use an API key, not a user login."""

import os
import secrets
from typing import Any

from fastapi import APIRouter, Body, Depends, Path, Response, Security, status
from fastapi.security import APIKeyHeader
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import UNAUTHENTICATED, ApiError, ErrorResponse
from app.schemas.integrations import EmployeeDataReceipt
from app.services import integration_service

router = APIRouter(prefix="/api/v1/integrations", tags=["Integrations"])

api_key_header = APIKeyHeader(name="X-Api-Key", auto_error=False)


def require_g2_api_key(api_key: str | None = Security(api_key_header)) -> None:
    expected = os.getenv("G2_API_KEY")
    # No key configured = nobody gets in
    if not expected or not api_key or not secrets.compare_digest(api_key.encode(), expected.encode()):
        raise ApiError(401, UNAUTHENTICATED, "Missing or wrong API key.")


@router.patch(
    "/employees/{personId}",
    response_model=EmployeeDataReceipt,
    dependencies=[Depends(require_g2_api_key)],
    responses={
        201: {"model": EmployeeDataReceipt},
        400: {"model": ErrorResponse},
        401: {"model": ErrorResponse},
    },
)
def patch_employee(
    response: Response,
    person_id: str = Path(alias="personId", max_length=50),
    changes: dict[str, Any] = Body(min_length=1, examples=[{"startDate": "2027-01-04"}]),
    db: Session = Depends(get_db),
) -> EmployeeDataReceipt:
    """Group 2 sends new or changed employee fields. 201 first time, 200 for follow-ups."""
    record, created = integration_service.save_employee_data(db, person_id, changes)
    if created:
        response.status_code = status.HTTP_201_CREATED
    return EmployeeDataReceipt(personId=person_id, created=created, fields=sorted(record.data))
