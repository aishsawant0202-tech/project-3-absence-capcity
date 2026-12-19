"""Entitlement and blackout validation for absence requests (Member 2, US-E09).

Member 1 calls validate_absence() before saving or updating a request.
Member 3 calls apply_approved_absence() when a request is approved and
revert_approved_absence() when an approved request is cancelled.

Agreed rules:
- Only working days count: weekends and Hesse public holidays are skipped.
- The balance is reduced only when a request is approved (pending requests
  do not reserve entitlement).
- Active blackout periods for all teams or for the employee's team block a request.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.errors import ApiError, NOT_FOUND, VALIDATION_ERROR
from app.models import (
    AbsenceEntitlement,
    AbsenceType,
    BlackoutPeriod,
    Employee,
    EmployeeStatus,
)
from app.services.public_holidays import working_days_by_year

BLACKOUT_PERIOD = "BLACKOUT_PERIOD"
NO_ENTITLEMENT = "NO_ENTITLEMENT"
INSUFFICIENT_ENTITLEMENT = "INSUFFICIENT_ENTITLEMENT"
NO_WORKING_DAYS = "NO_WORKING_DAYS"


def _remaining(entitlement: AbsenceEntitlement) -> Decimal:
    return (
        entitlement.allocated_amount
        + entitlement.carried_over_amount
        - entitlement.used_amount
    )


def _get_entitlement(
    db: Session,
    employee_id: int,
    absence_type_id: int,
    leave_period: int,
    lock: bool = False,
) -> AbsenceEntitlement | None:
    query = select(AbsenceEntitlement).where(
        AbsenceEntitlement.employee_id == employee_id,
        AbsenceEntitlement.absence_type_id == absence_type_id,
        AbsenceEntitlement.leave_period == leave_period,
    )

    if lock:
        query = query.with_for_update()

    return db.scalar(query)


def find_blocking_blackout(
    db: Session, team_id: int | None, start: date, end: date
) -> BlackoutPeriod | None:
    """First active blackout that overlaps the dates, for all teams or this team."""
    team_filter = BlackoutPeriod.team_id.is_(None)
    if team_id is not None:
        team_filter = or_(team_filter, BlackoutPeriod.team_id == team_id)

    query = (
        select(BlackoutPeriod)
        .where(
            BlackoutPeriod.is_active.is_(True),
            BlackoutPeriod.start_date <= end,
            BlackoutPeriod.end_date >= start,
            team_filter,
        )
        .order_by(BlackoutPeriod.start_date)
    )
    return db.scalars(query).first()


def validate_absence(
    db: Session,
    employee_id: int,
    absence_type_id: int,
    start_date: date,
    end_date: date,
    lock_entitlements: bool = False,
) -> dict:
    """Check dates, blackout periods and entitlement. Raise ApiError if invalid.

    Returns the number of working days and the balance per leave period.
    """

    # 1. Date order.
    if end_date < start_date:
        raise ApiError(400, VALIDATION_ERROR, "End date must not be before start date.")

    # 2. Active employee.
    employee = db.get(Employee, employee_id)
    if employee is None or employee.status != EmployeeStatus.ACTIVE:
        raise ApiError(404, NOT_FOUND, "Active employee not found.")

    # 3. Active absence type.
    absence_type = db.get(AbsenceType, absence_type_id)
    if absence_type is None or not absence_type.is_active:
        raise ApiError(
            400, VALIDATION_ERROR, "Selected absence type does not exist or is inactive."
        )

    # 4. Blackout periods.
    blackout = find_blocking_blackout(db, employee.team_id, start_date, end_date)
    if blackout is not None:
        raise ApiError(
            400,
            BLACKOUT_PERIOD,
            f"Absences are not allowed from {blackout.start_date} to "
            f"{blackout.end_date} ({blackout.name}).",
        )

    # 5. Working days (weekends and Hesse public holidays are skipped).
    days_by_year = working_days_by_year(start_date, end_date)
    total_days = sum(days_by_year.values())
    if total_days == 0:
        raise ApiError(
            400,
            NO_WORKING_DAYS,
            "The selected dates contain no working days (only weekends or public holidays).",
        )

    # 6. Entitlement, only for types that use the balance.
    periods = []
    if absence_type.deducts_entitlement:
        for year, days in sorted(days_by_year.items()):
            entitlement = _get_entitlement(
                db, employee_id, absence_type_id, year, lock=lock_entitlements
            )
            if entitlement is None:
                raise ApiError(
                    400,
                    NO_ENTITLEMENT,
                    f"No entitlement for {absence_type.name} in {year}.",
                )
            remaining = _remaining(entitlement)
            if Decimal(days) > remaining:
                raise ApiError(
                    400,
                    INSUFFICIENT_ENTITLEMENT,
                    f"Not enough {absence_type.name} left for {year}: "
                    f"{days} days requested, {remaining} days remaining.",
                )
            periods.append(
                {
                    "leave_period": year,
                    "working_days": days,
                    "remaining_before": float(remaining),
                    "remaining_after": float(remaining - days),
                }
            )

    return {
        "valid": True,
        "working_days": total_days,
        "deducts_entitlement": absence_type.deducts_entitlement,
        "periods": periods,
    }


def apply_approved_absence(
    db: Session,
    employee_id: int,
    absence_type_id: int,
    start_date: date,
    end_date: date,
) -> None:
    """Add the working days to used_amount when a request is approved.

    Does not commit: the caller commits together with the approval.
    """
    absence_type = db.get(AbsenceType, absence_type_id)
    if absence_type is None or not absence_type.deducts_entitlement:
        return
    for year, days in working_days_by_year(start_date, end_date).items():
        entitlement = _get_entitlement(
            db, employee_id, absence_type_id, year, lock=True
        )
        if entitlement is not None:
            entitlement.used_amount = entitlement.used_amount + days


def revert_approved_absence(
    db: Session,
    employee_id: int,
    absence_type_id: int,
    start_date: date,
    end_date: date,
) -> None:
    """Give the days back when an approved request is cancelled or amended.

    Does not commit: the caller commits together with the cancellation or amendment.
    """
    absence_type = db.get(AbsenceType, absence_type_id)
    if absence_type is None or not absence_type.deducts_entitlement:
        return
    for year, days in working_days_by_year(start_date, end_date).items():
        entitlement = _get_entitlement(
            db, employee_id, absence_type_id, year, lock=True
        )
        if entitlement is not None:
            entitlement.used_amount = max(Decimal(0), entitlement.used_amount - days)
