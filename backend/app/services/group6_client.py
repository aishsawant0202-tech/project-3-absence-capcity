"""Client for Group 6 External Recruiting API (Member 3, Sprint 3, US-S3-02/03).

PURPOSE
The only place that talks to Group 6 over HTTP. Everything else calls these functions.

Settings (environment variables, never in code or Git):
- GROUP6_BASE_URL  address of Group 6's backend, e.g. https://<their-app>.azurecontainerapps.io
- GROUP6_API_KEY   our key, sent in the header X-API-Key
- GROUP6_EVENT_API_KEY  optional: our EVENT_READER key for GET /api/events (US-S3-01).
                        Not set = GROUP6_API_KEY is used for the events too.

Group 6 contract: openapi-draft-us06-us07 0.13.0-draft
- POST /api/requests     create a request (201 new, 200 same source + sourceReference again)
- GET  /api/requests/{id} one request with its status
- GET  /api/catalogue     roles (roleId) and seniority levels
- GET  /api/events?after_id=&limit=  events for Group 3, oldest first (US-S3-01, contract 0.13.0)

Only the standard library is used (urllib), so the Docker image needs no new package.
Tests replace the HTTP sender with a fake one (set_sender), so no real network is used.
"""

import json
import logging
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Callable

log = logging.getLogger("group6")

TIMEOUT_SECONDS = 10


class Group6Error(Exception):
    """Group 6 could not be used. `kind` says why, the text is safe to show (no secrets)."""

    def __init__(self, kind: str, message: str, status: int | None = None):
        super().__init__(message)
        self.kind = kind          # NOT_CONFIGURED, UNREACHABLE, REJECTED, UNEXPECTED
        self.status = status      # HTTP status of Group 6, if there was an answer


@dataclass
class HttpResult:
    status: int
    body: bytes


# (method, url, headers, body) -> HttpResult; raises OSError when Group 6 cannot be reached
Sender = Callable[[str, str, dict[str, str], bytes | None], HttpResult]


def _urllib_sender(method: str, url: str, headers: dict[str, str], body: bytes | None) -> HttpResult:
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return HttpResult(response.status, response.read())
    except urllib.error.HTTPError as error:  # 4xx / 5xx still has an answer
        return HttpResult(error.code, error.read())


_sender: Sender = _urllib_sender


def set_sender(sender: Sender | None) -> None:
    """Tests use this to replace the network with a fake Group 6 (None = real network)."""
    global _sender
    _sender = sender or _urllib_sender


def _settings(key_name: str = "GROUP6_API_KEY") -> tuple[str, str]:
    base_url = os.getenv("GROUP6_BASE_URL", "").strip().rstrip("/")
    api_key = os.getenv(key_name, "").strip() or os.getenv("GROUP6_API_KEY", "").strip()
    if not base_url or not api_key:
        raise Group6Error("NOT_CONFIGURED", "The connection to Group 6 is not configured yet.")
    return base_url, api_key


def _call(
    method: str, path: str, payload: dict | None = None, key_name: str = "GROUP6_API_KEY"
) -> tuple[int, object]:
    base_url, api_key = _settings(key_name)
    headers = {"X-API-Key": api_key, "Accept": "application/json"}
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode("utf-8")
    try:
        result = _sender(method, base_url + path, headers, body)
    except OSError as error:  # DNS, refused, timeout
        log.warning("Group 6 not reachable: %s %s (%s)", method, path, type(error).__name__)
        raise Group6Error("UNREACHABLE", "Group 6 cannot be reached at the moment.") from None

    try:
        data = json.loads(result.body.decode("utf-8")) if result.body else None
    except (ValueError, UnicodeDecodeError):
        data = None
    log.info("Group 6 answered %s %s %s", method, path, result.status)
    return result.status, data


def _detail(data: object) -> str:
    """A short, safe text from Group 6's error answer ({"detail": ...})."""
    if isinstance(data, dict) and "detail" in data:
        detail = data["detail"]
        if isinstance(detail, dict):
            detail = detail.get("message") or detail.get("code")
        return str(detail)[:300]
    return "no details"


def create_request(payload: dict) -> dict:
    """POST /api/requests. Returns Group 6's request (status, requestId ...)."""
    status, data = _call("POST", "/api/requests", payload)
    if status in (200, 201) and isinstance(data, dict) and data.get("requestId"):
        return data
    if status in (401, 403):
        raise Group6Error("REJECTED", "Group 6 refused our API key.", status)
    if status in (404, 409, 422):
        raise Group6Error("REJECTED", f"Group 6 refused the request: {_detail(data)}", status)
    raise Group6Error("UNEXPECTED", f"Group 6 answered with status {status}.", status)


def get_request(request_id: str) -> dict:
    """GET /api/requests/{id}. Used for the status (US-S3-03)."""
    status, data = _call("GET", f"/api/requests/{request_id}")
    if status == 200 and isinstance(data, dict):
        return data
    if status == 404:
        raise Group6Error("REJECTED", "Group 6 does not know this request.", status)
    if status in (401, 403):
        raise Group6Error("REJECTED", "Group 6 refused our API key.", status)
    raise Group6Error("UNEXPECTED", f"Group 6 answered with status {status}.", status)


def get_catalogue() -> dict:
    """GET /api/catalogue: role categories with roles (roleId) and seniority levels."""
    status, data = _call("GET", "/api/catalogue")
    if status == 200 and isinstance(data, dict):
        return data
    raise Group6Error("UNEXPECTED", f"Group 6 answered with status {status}.", status)


def get_events(after_id: int, limit: int = 100) -> list[dict]:
    """GET /api/events?after_id=..&limit=..: Group 6's events for us, oldest first (US-S3-01).

    Group 6 answers with a list. If it is wrapped in an object (items / events / data),
    we unpack it, so a small change on their side does not break us.
    """
    status, data = _call(
        "GET", f"/api/events?after_id={int(after_id)}&limit={int(limit)}", key_name="GROUP6_EVENT_API_KEY"
    )
    if status == 200:
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
        if isinstance(data, dict):
            for key in ("items", "events", "data", "results"):
                if isinstance(data.get(key), list):
                    return [item for item in data[key] if isinstance(item, dict)]
        raise Group6Error("UNEXPECTED", "Group 6 sent the events in an unknown format.", status)
    if status in (401, 403):
        raise Group6Error("REJECTED", "Group 6 refused our API key for the events (EVENT_READER key needed).", status)
    raise Group6Error("UNEXPECTED", f"Group 6 answered with status {status}.", status)