from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.g2_new_employee_event import G2NewEmployeeEvent
from app.schemas.integrations import NewEmployeeRegisteredEvent


def store_new_employee_event(db: Session, event: NewEmployeeRegisteredEvent) -> bool:
    """Save the event. Returns False if this eventId was already received."""
    event_id = str(event.eventId)
    if db.get(G2NewEmployeeEvent, event_id):
        return False

    db.add(G2NewEmployeeEvent(
        event_id=event_id,
        employee_ref=str(event.employeeId),
        version=event.version,
        department=event.department,
        start_date=event.startDate,
        end_date=event.endDate,
        vacation_days_per_year=event.vacationDaysPerYear,
    ))
    try:
        db.commit()
    except IntegrityError:
        # The same event arrived twice at the same moment
        db.rollback()
        if db.get(G2NewEmployeeEvent, event_id):
            return False
        raise
    return True
