"""Endpoints other groups call. They use an API key, not a user login."""

import os
import secrets

from fastapi import APIRouter, Depends, Security, status
from fastapi.security import APIKeyHeader
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import UNAUTHENTICATED, ApiError, ErrorResponse
from app.schemas.integrations import EventReceipt, NewEmployeeRegisteredEvent
from app.services import integration_service

router = APIRouter(prefix="/api/v1/integrations", tags=["Integrations"])

api_key_header = APIKeyHeader(name="X-Api-Key", auto_error=False)


def require_g2_api_key(api_key: str | None = Security(api_key_header)) -> None:
    expected = os.getenv("G2_API_KEY")
    # No key configured = nobody gets in
    if not expected or not api_key or not secrets.compare_digest(api_key.encode(), expected.encode()):
        raise ApiError(401, UNAUTHENTICATED, "Missing or wrong API key.")


@router.post(
    "/g2/new-employee",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=EventReceipt,
    dependencies=[Depends(require_g2_api_key)],
    responses={400: {"model": ErrorResponse}, 401: {"model": ErrorResponse}},
)
def receive_new_employee(event: NewEmployeeRegisteredEvent, db: Session = Depends(get_db)) -> EventReceipt:
    stored = integration_service.store_new_employee_event(db, event)
    return EventReceipt(eventId=event.eventId, duplicate=not stored)
