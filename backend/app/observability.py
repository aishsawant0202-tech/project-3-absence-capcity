"""Structured logs and request IDs (Member 3, Sprint 3, US-S3-08).

PURPOSE
Every log line is one JSON object, so Azure Log Analytics can filter and count it:
    {"timestamp": "...", "level": "INFO", "logger": "request", "message": "GET /api/v1/teams 200",
     "request_id": "...", "method": "GET", "path": "/api/v1/teams", "status": 200, "duration_ms": 12.3}

- One "request" line per HTTP request: method, path, status code and duration.
  These lines are our basic metrics (request count, error count, response time).
- Request ID: taken from the X-Request-ID header (nginx sets it) or created here.
  It is sent back in the response header and added to every log line of that request,
  so one request can be followed from nginx to the backend.

PRIVACY (Sprint 3 PDF, page 9, section E)
Only method, path, status, duration and request ID are logged: no query string, no request or
response body, no headers, no tokens, passwords or absence reasons. /health is not logged,
because Docker and Azure call it every few seconds.
"""

import json
import logging
import time
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone

from fastapi import FastAPI, Request

REQUEST_ID_HEADER = "X-Request-ID"
NOT_LOGGED_PATHS = {"/health"}

# The request ID of the request that is being handled right now (empty outside a request)
request_id_var: ContextVar[str] = ContextVar("request_id", default="")

request_log = logging.getLogger("request")

# Extra fields that may be added to a log line with logger.info(..., extra={...})
_EXTRA_FIELDS = ("method", "path", "status", "duration_ms")


class JsonFormatter(logging.Formatter):
    """Writes a log record as one line of JSON."""

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        request_id = request_id_var.get()
        if request_id:
            entry["request_id"] = request_id
        for field in _EXTRA_FIELDS:
            if hasattr(record, field):
                entry[field] = getattr(record, field)
        if record.exc_info:
            # The error type and where it happened, so failures can be diagnosed
            entry["error"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=False)


def configure_logging(level: int = logging.INFO) -> None:
    """Send all application logs as JSON to standard output (Azure collects stdout)."""
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    # Uvicorn's own lines also become JSON; its access log is replaced by our request lines
    for name in ("uvicorn", "uvicorn.error"):
        uvicorn_logger = logging.getLogger(name)
        uvicorn_logger.handlers = []
        uvicorn_logger.propagate = True
    access = logging.getLogger("uvicorn.access")
    access.handlers = []
    access.propagate = False
    access.disabled = True


def _clean_request_id(value: str | None) -> str:
    """Use the caller's ID only if it is short and harmless, otherwise create a new one."""
    if value and len(value) <= 64 and all(c.isalnum() or c in "-_." for c in value):
        return value
    return uuid.uuid4().hex


def add_request_logging(app: FastAPI) -> None:
    """Add the request ID and one log line per request to the app."""

    @app.middleware("http")
    async def request_id_and_log(request: Request, call_next):
        request_id = _clean_request_id(request.headers.get(REQUEST_ID_HEADER))
        token = request_id_var.set(request_id)
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers[REQUEST_ID_HEADER] = request_id
            return response
        finally:
            path = request.url.path
            if path not in NOT_LOGGED_PATHS:
                duration_ms = round((time.perf_counter() - start) * 1000, 1)
                level = logging.ERROR if status >= 500 else logging.WARNING if status >= 400 else logging.INFO
                request_log.log(
                    level,
                    "%s %s %s",
                    request.method,
                    path,
                    status,
                    extra={
                        "method": request.method,
                        "path": path,
                        "status": status,
                        "duration_ms": duration_ms,
                    },
                )
            request_id_var.reset(token)
