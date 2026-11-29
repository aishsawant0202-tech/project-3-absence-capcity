
from datetime import date

from app.database import SessionLocal
from app.models import (
    Employee,
    EmployeeStatus,
    EmploymentType,
    UserAccount,
    SystemRole,
    AccountStatus,
)
from app.security import hash_password


db = SessionLocal()

try:
    username = "teamlead"
    password = "TeamLead123!"
    email = "teamlead.demo@example.com"

    # Check whether the account already exists
    existing_account = db.query(UserAccount).filter_by(
        username=username
    ).first()

    if existing_account:
        print("Team Lead test account already exists.")

    else:
        # Check whether the employee email already exists
        existing_employee = db.query(Employee).filter_by(
            email=email
        ).first()

        if existing_employee:
            raise ValueError(
                f"Employee email {email} already exists. "
                "Please check the existing employee record."
            )

        # Create employee
        employee = Employee(
            first_name="Team",
            last_name="Lead",
            email=email,
            employment_type=EmploymentType.PERMANENT,
            working_time_share=1.00,
            start_date=date.today(),
            status=EmployeeStatus.ACTIVE,
        )

        db.add(employee)
        db.flush()

        # Create linked Team Lead account
        account = UserAccount(
            employee_id=employee.id,
            username=username,
            password_hash=hash_password(password),
            system_role=SystemRole.TEAM_LEAD,
            status=AccountStatus.ACTIVE,
            must_change_password=False,
        )

        db.add(account)
        db.commit()

        print("Team Lead test account created successfully.")
        print("Username:", username)
        print("Employee ID:", employee.id)
        print("Account ID:", account.id)

except Exception:
    db.rollback()
    raise

finally:
    db.close()
