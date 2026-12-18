"""Create the German absence types (Member 2, dev helper).

Run once:  python seed_absence_types.py
Safe to run again: existing types (same code) are not created twice.
VACATION gets the name "Annual leave" (German: Erholungsurlaub).
No type requires a substitute, so the employee form does not ask for one.

German rules used:
- Annual leave (BUrlG): uses the annual entitlement.
- Educational leave (Hessian HBUG): 5 days per year, own entitlement.
- Sick leave / child sick leave (EFZG section 5): no entitlement, doctor's note (eAU)
  when longer than 3 calendar days.
- Special leave (BGB section 616): no entitlement; the employee requests it and HR Admin approves it.
- Unpaid leave: no entitlement; the employee requests it, the lead decides.
"""

from app.database import SessionLocal
import app.models  # noqa: F401  (loads all models)
from app.models import AbsenceType

# code, name, description, uses entitlement, doctor's note after (days), requires substitute, HR only
GERMAN_TYPES = [
    ("VACATION", "Annual leave", "Erholungsurlaub (BUrlG)", True, None, False, False),
    ("EDUCATION", "Educational leave", "Bildungsurlaub (Hesse, HBUG): 5 days per year", True, None, False, False),
    ("SICK", "Sick leave", "Krankheit: doctor's note (eAU) after 3 calendar days (EFZG section 5)", False, 3, False, False),
    ("CHILD_SICK", "Child sick leave", "Kinderkrankentage: doctor's note for the child", False, 3, False, False),
    ("SPECIAL", "Special leave", "Sonderurlaub: wedding, birth, bereavement (granted by HR)", False, None, False, True),
    ("UNPAID", "Unpaid leave", "Unbezahlter Urlaub", False, None, False, False),
]


def main() -> None:
    db = SessionLocal()
    try:
        for code, name, description, deducts, note_after, substitute, hr_only in GERMAN_TYPES:
            existing = db.query(AbsenceType).filter(AbsenceType.code == code).one_or_none()
            if existing is not None:
                if code == "VACATION" and existing.name != name:
                    print(f"RENAMED  {code}: {existing.name} -> {name}")
                    existing.name = name
                else:
                    print(f"EXISTS   {code}: {existing.name}")
                if existing.medical_certificate_after_days is None and note_after is not None:
                    existing.medical_certificate_after_days = note_after
                if existing.requires_substitute and not substitute:
                    existing.requires_substitute = False
                    print(f"         {code}: substitute is no longer required")
                if hr_only and not existing.hr_only:
                    existing.hr_only = True
                    print(f"         {code}: now approved by HR")
                continue
            db.add(
                AbsenceType(
                    code=code,
                    name=name,
                    description=description,
                    deducts_entitlement=deducts,
                    requires_substitute=substitute,
                    affects_capacity=True,
                    medical_certificate_after_days=note_after,
                    hr_only=hr_only,
                    is_active=True,
                )
            )
            print(f"CREATED  {code}: {name}")
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    main()
