"""Tests for GET /health (Member 3, Sprint 3, US-S3-07).

PURPOSE
Prove the two promises of the health endpoint:
1. Database works  -> 200 "ok", and no login is needed.
2. Database broken -> 503 "unhealthy", and no secrets appear in the answer.
"""

from sqlalchemy.exc import OperationalError

from app.database import get_db
from app.main import app


def test_health_ok_without_login(client):
    # client = a fake browser from conftest.py, with a test database that works.
    # We send NO token, like Docker and Azure.
    r = client.get("/health")

    assert r.status_code == 200
    assert r.json() == {"status": "ok", "service": "absence-capacity-api", "database": "ok"}


def test_health_503_when_database_is_down(client):
    # A fake database that always fails, like a stopped database server.
    # Its error message contains a "password" on purpose, to check it is not shown.
    class BrokenSession:
        def execute(self, *args, **kwargs):
            raise OperationalError("SELECT 1", {}, Exception("password=secret host=db"))

    def broken_db():
        yield BrokenSession()

    # Give /health the broken database instead of the real one, only for this test.
    saved = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = broken_db
    try:
        r = client.get("/health")
    finally:
        app.dependency_overrides[get_db] = saved  # put the working test database back

    assert r.status_code == 503
    assert r.json()["status"] == "unhealthy"
    assert r.json()["database"] == "error"
    assert "secret" not in r.text  # no error details or secrets in the answer