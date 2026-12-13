# Entitlement and blackout validation (Member 2, US-E09)

Interface for Member 1 (absence requests) and Member 3 (approvals).

## Agreed rules

- Only **working days** count: Monday to Friday, without **Hesse public holidays**.
- The balance is reduced **only when a request is approved**. Pending requests do not reserve entitlement.
- An **active blackout period** for all teams, or for the employee's team, blocks a request.
- Entitlement is checked only for absence types with `deducts_entitlement = true`.
- A request across two years (for example 28 Dec to 5 Jan) is checked against both years' entitlements.

## For Member 1: before saving or updating a request

```python
from app.services.absence_validation_service import validate_absence

validate_absence(db, employee_id, absence_type_id, start_date, end_date)
```

It raises `ApiError` when the request is invalid, otherwise returns the working days and balance.

| Error code | Status | When |
|---|---|---|
| `VALIDATION_ERROR` | 400 | End date before start date, or absence type missing/inactive |
| `NOT_FOUND` | 404 | Employee missing or inactive |
| `BLACKOUT_PERIOD` | 400 | Dates overlap an active blackout period |
| `NO_WORKING_DAYS` | 400 | Only weekends or public holidays selected |
| `NO_ENTITLEMENT` | 400 | No entitlement for that type and year |
| `INSUFFICIENT_ENTITLEMENT` | 400 | Not enough days left |

Note: the balance check does not include other pending requests, because pending requests do not reserve entitlement.

## For Member 3: when a request is approved or an approved request is cancelled

```python
from app.services.absence_validation_service import (
    apply_approved_absence,
    revert_approved_absence,
)

apply_approved_absence(db, employee_id, absence_type_id, start_date, end_date)   # on approve
revert_approved_absence(db, employee_id, absence_type_id, start_date, end_date)  # on cancel of an approved request
db.commit()
```

These functions do not commit, so the change is saved together with the approval.

## API

| Method | Path | Who |
|---|---|---|
| POST | `/api/v1/absence-validation` | HR Admin, or the employee for themself |
| GET | `/api/v1/public-holidays?year=2026` | Any logged-in user |

Example body for `POST /api/v1/absence-validation`:

```json
{ "employeeId": 2, "absenceTypeId": 1, "startDate": "2026-06-01", "endDate": "2026-06-05" }
```

Response (Fronleichnam on 4 June 2026 is not counted):

```json
{
  "valid": true,
  "workingDays": 4,
  "deductsEntitlement": true,
  "periods": [
    { "leavePeriod": 2026, "workingDays": 4, "remainingBefore": 30.0, "remainingAfter": 26.0 }
  ]
}
```
