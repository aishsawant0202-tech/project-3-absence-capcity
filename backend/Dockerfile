# Backend image: FastAPI + Alembic (Member 3, Sprint 3, US-S3-05)
# All settings come from environment variables (DATABASE_URL, JWT_SECRET_KEY, ...),
# never from a file inside the image.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
# Migrations, so the container can create the tables in a new (empty) database
COPY alembic ./alembic
COPY alembic.ini .
# Dev helpers (test accounts, German absence types); only run on purpose, never at start
COPY create_test_accounts.py create_test_team_lead.py create_test_user.py seed_absence_types.py ./

# Do not run as root
RUN useradd --create-home --uid 10001 appuser
USER appuser

EXPOSE 8000

# Docker asks /health every 30 s; 503 (database down) marks the container unhealthy
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).status == 200 else 1)"

# First bring the database up to date (creates the tables on the first start), then start the API.
# --proxy-headers: the app runs behind a proxy (nginx / Azure) that terminates HTTPS.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]