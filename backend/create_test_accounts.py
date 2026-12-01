"""DEV ONLY – local test data. Never run this against a shared, staging or production database.

Gives every ACTIVE employee without a login a user account, so the team-lead flows can be tested.
Only adds accounts; existing employees, teams and accounts are not changed.
Username = first name in lowercase (a number is added if taken).
Password = TEST_ACCOUNT_PASSWORD from the environment, else the well-known dev default below –
the same for every account, so these accounts are not secure.
Role = TEAM_LEAD if the employee currently leads a team, else EMPLOYEE.
Safe to run again: employees who already have an account are skipped.

Safety: refuses to run unless DATABASE_URL points to a local database (localhost / 127.0.0.1 /
the docker-compose service "db"). Set ALLOW_TEST_ACCOUNTS=1 to override on purpose.

Run (in backend/, venv active):  python create_test_accounts.py
"""

import os
import sys

from sqlalchemy import select
from sqlalchemy.engine import make_url

from app.database import DATABASE_URL, SessionLocal
from app.models import AccountStatus, Employee, EmployeeStatus, SystemRole, Team, UserAccount
from app.security import hash_password

DEV_DEFAULT_PASSWORD = "Employee123!"  # dev only, documented on purpose; never used outside local testing
PASSWORD = os.getenv("TEST_ACCOUNT_PASSWORD") or DEV_DEFAULT_PASSWORD
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "db", None}

host = make_url(DATABASE_URL).host
if host not in LOCAL_HOSTS and os.getenv("ALLOW_TEST_ACCOUNTS") != "1":
    sys.exit(f"Refusing to create test accounts: database host '{host}' is not local. "
             "This script is for local development only (set ALLOW_TEST_ACCOUNTS=1 to override).")

db = SessionLocal()

try:
    has_account = set(db.scalars(select(UserAccount.employee_id)))
    usernames = set(db.scalars(select(UserAccount.username)))
    lead_ids = set(db.scalars(select(Team.team_lead_employee_id).where(Team.team_lead_employee_id.is_not(None))))
    password_hash = hash_password(PASSWORD)

    employees = db.scalars(
        select(Employee).where(Employee.status == EmployeeStatus.ACTIVE).order_by(Employee.id)
    ).all()

    created = []
    for employee in employees:
        if employee.id in has_account:
            continue

        base = employee.first_name.strip().lower().replace(" ", "")
        username, n = base, 2
        while username in usernames:
            username, n = f"{base}{n}", n + 1
        usernames.add(username)

        role = SystemRole.TEAM_LEAD if employee.id in lead_ids else SystemRole.EMPLOYEE
        db.add(UserAccount(
            employee_id=employee.id,
            username=username,
            password_hash=password_hash,
            system_role=role,
            status=AccountStatus.ACTIVE,
            must_change_password=False,
        ))
        created.append((employee.id, f"{employee.first_name} {employee.last_name}", username, role.value))

    db.commit()

    if not created:
        print("Every active employee already has an account.")
    for emp_id, name, username, role in created:
        print(f"employee {emp_id} {name}: username={username} role={role}")
    if created:
        print(f"Password for all new accounts: {PASSWORD}")

except Exception:
    db.rollback()
    raise

finally:
    db.close()
