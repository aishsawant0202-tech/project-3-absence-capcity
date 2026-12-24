"""Health endpoint for Docker and Azure (Member 3, Sprint 3, US-S3-07).

PURPOSE
Docker and Azure call GET /health every few seconds to ask: "Is the backend running,
and can it reach its database?"
- 200 {"status": "ok", ...}        everything works
- 503 {"status": "unhealthy", ...} the database cannot be reached
  Azure then marks the container as not ready and can restart it.

RULES (Sprint 3 PDF, page 9, section E "Observability")
- Clear healthy/unhealthy result.
- No secrets, connection strings or error details in the answer. The error only goes to the log.
- Checks the database, but stays cheap (one tiny query), because it is called very often.
- No login needed: Docker and Azure have no token.
"""

import logging

from fastapi import APIRouter, Depends, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db

# Logger named "health": errors from this file show up in the log with this name.
log = logging.getLogger("health")

# A router is a small group of endpoints. main.py adds it to the app.
# tags=["Health"] shows it under "Health" in Swagger (/docs).
router = APIRouter(tags=["Health"])

# Name of our service in the answer, so it is clear which API answered.
SERVICE_NAME = "absence-capacity-api"


@router.get(
    "/health",
    summary="Is the API running and can it reach the database?",
    description="200 when the database answers, 503 when it does not. No login needed.",
)
def health_check(response: Response, db: Session = Depends(get_db)) -> dict[str, str]:
    # response: lets us change the HTTP status code (200 -> 503).
    # db: a database session, given to us by FastAPI through get_db.

    # 1. Ask the database the smallest possible question.
    try:
        db.execute(text("SELECT 1"))  # cheap: no table is read
        database = "ok"
    except Exception:
        # Any database problem (server down, wrong password, network) means "unhealthy".
        # The details go to the log only, never into the answer.
        log.exception("Health check: database is not reachable")
        database = "error"

    # 2. Decide the result.
    healthy = database == "ok"
    if not healthy:
        response.status_code = 503  # 503 = Service Unavailable

    # 3. Send a short answer without any secrets.
    return {
        "status": "ok" if healthy else "unhealthy",
        "service": SERVICE_NAME,
        "database": database,
    }