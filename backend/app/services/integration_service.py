from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.g2_employee_record import G2EmployeeRecord


def save_employee_data(db: Session, person_id: str, changes: dict[str, Any]) -> tuple[G2EmployeeRecord, bool]:
    """Create the record, or merge the sent fields into it. Returns (record, created)."""
    record = db.get(G2EmployeeRecord, person_id, with_for_update=True)
    if record is None:
        record = G2EmployeeRecord(person_id=person_id, data=changes)
        db.add(record)
        try:
            db.commit()
            return record, True
        except IntegrityError:
            # Another request created it at the same moment: merge into that one
            db.rollback()
            record = db.get(G2EmployeeRecord, person_id, with_for_update=True)
            if record is None:
                raise

    record.data = {**record.data, **changes}  # new dict, so SQLAlchemy saves it
    db.commit()
    return record, False
