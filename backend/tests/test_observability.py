"""Tests for structured logs and request IDs (Member 3, Sprint 3, US-S3-08).

PURPOSE
Prove that:
1. every response carries a request ID (ours, or the one nginx sent),
2. each request writes one JSON log line with method, path, status and duration,
3. errors are logged as WARNING (4xx), and /health is not logged,
4. no token, password or query string ends up in the log.
"""

import json
import logging

from app.observability import JsonFormatter


def _request_records(caplog):
    return [r for r in caplog.records if r.name == "request"]


def test_response_has_a_new_request_id(client):
    r = client.get("/")

    assert len(r.headers["X-Request-ID"]) == 32  # uuid4 hex


def test_request_id_from_nginx_is_kept(client):
    r = client.get("/", headers={"X-Request-ID": "abc-123"})

    assert r.headers["X-Request-ID"] == "abc-123"


def test_unsafe_request_id_is_replaced(client):
    r = client.get("/", headers={"X-Request-ID": "bad id\nwith newline"})

    assert r.headers["X-Request-ID"] != "bad id\nwith newline"
    assert len(r.headers["X-Request-ID"]) == 32


def test_one_log_line_per_request_with_metrics_fields(client, caplog):
    caplog.set_level(logging.INFO, logger="request")

    client.get("/", headers={"X-Request-ID": "trace-1"})

    records = _request_records(caplog)
    assert len(records) == 1
    line = json.loads(JsonFormatter().format(records[0]))
    assert line["level"] == "INFO"
    assert line["method"] == "GET"
    assert line["path"] == "/"
    assert line["status"] == 200
    assert isinstance(line["duration_ms"], float)
    assert line["timestamp"].endswith("+00:00")


def test_client_error_is_logged_as_warning(client, caplog):
    caplog.set_level(logging.INFO, logger="request")

    r = client.get("/api/v1/teams")  # no token -> 401

    assert r.status_code == 401
    records = _request_records(caplog)
    assert records[-1].levelname == "WARNING"
    assert records[-1].status == 401


def test_health_is_not_logged(client, caplog):
    caplog.set_level(logging.INFO, logger="request")

    client.get("/health")

    assert _request_records(caplog) == []


def test_no_token_password_or_query_string_in_log(client, caplog):
    caplog.set_level(logging.INFO, logger="request")

    client.post(
        "/api/auth/login?reason=private",
        json={"username": "nobody", "password": "SuperSecret123"},
        headers={"Authorization": "Bearer my-secret-token"},
    )

    text = "\n".join(JsonFormatter().format(r) for r in _request_records(caplog))
    assert "/api/auth/login" in text
    assert "SuperSecret123" not in text
    assert "my-secret-token" not in text
    assert "private" not in text
