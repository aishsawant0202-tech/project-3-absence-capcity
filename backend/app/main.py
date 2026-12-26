from fastapi import FastAPI

from app.errors import register_error_handlers
from app.routers import absence_types, absences, accounts, approvals, auth, employees, teams, capacity_calendar, coverage,  employee_capacity_forecast   # absence_types = Member 2 (US-E01)

app = FastAPI(
    title="Absence & Capacity API",
    description="Backend for the Project 3 Absence & Capacity application.",
    version="0.1.0",
)
register_error_handlers(app)  # every error -> {"error": {"code", "message", "details"}} (contract v2, 1.2)

# JSON logs, request IDs and one log line per request (Member 3, Sprint 3, US-S3-08)
from app.observability import add_request_logging, configure_logging
configure_logging()
add_request_logging(app)

app.include_router(teams.router)
app.include_router(capacity_calendar.router) 
app.include_router(coverage.router)
app.include_router(auth.router)
app.include_router(employees.router)       # Add the employee URLs (/api/v1/employees) to the app
app.include_router(absences.router)
app.include_router(accounts.router)
app.include_router(absence_types.router)   # Absence type management for HR Admin (Member 2)
app.include_router(approvals.router)       # Approval Management: Team Lead / HR Admin decisions (Member 3)
from app.routers import notifications
app.include_router(notifications.router)  # In-app notifications for approval decisions (Member 3)
app.include_router(employee_capacity_forecast.router)

# GET /health: checks the API and the database (Member 3, Sprint 3, US-S3-07)
from app.routers import health
app.include_router(health.router)


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    return {
        "message": "Absence & Capacity API is running.",
        "docs": "/docs",
    }
from app.routers import entitlements
app.include_router(entitlements.router)
from app.routers import blackout_periods
app.include_router(blackout_periods.router)
from app.routers import absence_validation
app.include_router(absence_validation.router)
from app.routers import entitlement_history
app.include_router(entitlement_history.router)

from app.routers import special_leaves
app.include_router(special_leaves.router)

# Automatic year-end carry-over and expiry, checked once a day (Member 2, US-E05)
from app.services import year_end_job
year_end_job.start(app)

# Doctor's notes (eAU) for sick leave (Member 2, US-E11)
from app.routers import medical_certificates
app.include_router(medical_certificates.router)

# External expert requests to Group 6 (Member 3, Sprint 3, US-S3-02)
from app.routers import external_experts
app.include_router(external_experts.router)
