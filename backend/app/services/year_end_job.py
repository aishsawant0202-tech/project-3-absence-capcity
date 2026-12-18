"""Automatic year-end job for leave entitlements (Member 2, US-E05).

German law (BUrlG section 7): leave must be taken in the calendar year. Unused days move into
the next year and must be taken by 31 March; after that, unused carried-over days expire.
Company rule: at most 5 days move into the next year.

Nobody has to press a button. When the backend starts, and then once a day, it checks:
- from 1 January: carry over the remaining days of last year (creates the new year's
  entitlement if it is missing),
- from 1 April: remove carried-over days of this year that were not used.
Both steps are safe to repeat: nothing is done twice.
"""

import asyncio
import logging
import os
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import CurrentUser
from app.models import SystemRole
from app.models.user_account import AccountStatus, UserAccount
from app.services import entitlement_history_service as service

log = logging.getLogger("year_end_job")

CHECK_EVERY_SECONDS = 24 * 60 * 60  # once a day


def _hr_admin(db: Session) -> CurrentUser | None:
    """The job writes the history in the name of the first active HR Admin."""
    account = db.scalar(
        select(UserAccount)
        .where(
            UserAccount.system_role == SystemRole.HR_ADMIN,
            UserAccount.status == AccountStatus.ACTIVE,
        )
        .order_by(UserAccount.id)
    )
    return None if account is None else CurrentUser(role=SystemRole.HR_ADMIN, employee_id=account.employee_id)


def run_year_end_job(db: Session, today: date | None = None) -> str:
    """Run what is due today. Returns a short text for the log."""
    today = today or date.today()
    user = _hr_admin(db)
    if user is None:
        return "skipped: no active HR Admin account"

    carried = service.run_year_end_carry_over(db, user, today.year - 1)
    text = f"carry-over {today.year - 1}->{today.year}: {carried.done} changed"

    deadline = date(today.year, service.CARRY_OVER_DEADLINE_MONTH, service.CARRY_OVER_DEADLINE_DAY)
    if today > deadline:
        expired = service.run_carry_over_expiry(db, user, today.year, today=today)
        text += f"; expiry {today.year}: {expired.done} changed"
    return text


def _run_once() -> None:
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        log.info("Year-end job: %s", run_year_end_job(db))
    except Exception:  # the job must never stop the backend
        db.rollback()
        log.exception("Year-end job failed")
    finally:
        db.close()


async def _loop() -> None:
    while True:
        await asyncio.to_thread(_run_once)
        await asyncio.sleep(CHECK_EVERY_SECONDS)


def job_enabled() -> bool:
    """Off for the tests (in-memory SQLite) and when YEAR_END_JOB=off in .env."""
    if os.getenv("YEAR_END_JOB", "on").lower() == "off":
        return False
    return not os.getenv("DATABASE_URL", "").startswith("sqlite")


def start(app) -> None:
    """Start the daily check when the backend starts."""

    async def _start_year_end_job() -> None:
        if job_enabled():
            app.state.year_end_task = asyncio.create_task(_loop())

    app.router.on_startup.append(_start_year_end_job)
