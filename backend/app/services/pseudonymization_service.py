
"""HMAC-SHA256 pseudonymisation for Group 5 People Analytics."""

import hashlib
import hmac
import os


ENV_SECRET_NAME = "GROUP5_PSEUDONYMIZATION_SECRET"
IDENTIFIER_PREFIX = "EMP-"


def get_pseudonymous_employee_id(
    employee_id: int | str,
    secret: str | None = None,
) -> str:
    """
    Generate a stable pseudonymous employee identifier.

    The same employee ID and secret always produce the same result.
    The original employee ID cannot be recovered from the HMAC digest.
    """

    if employee_id is None or not str(employee_id).strip():
        raise ValueError("Employee ID must not be empty.")

    secret = secret or os.getenv(ENV_SECRET_NAME)

    if not secret:
        raise RuntimeError(
            f"{ENV_SECRET_NAME} is not configured."
        )

    if not isinstance(secret, str):
        raise ValueError("Pseudonymisation secret must be a string.")

    canonical_id = str(employee_id).strip()

    message = f"group5:employee:{canonical_id}".encode("utf-8")

    digest = hmac.new(
        secret.encode("utf-8"),
        message,
        hashlib.sha256,
    ).hexdigest()

    return f"{IDENTIFIER_PREFIX}{digest}"
