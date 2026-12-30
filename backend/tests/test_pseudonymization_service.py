
import pytest

from app.services.pseudonymization_service import (
    get_pseudonymous_employee_id,
)


TEST_SECRET = "test-secret-for-group5"


def test_same_employee_generates_same_pseudonymous_id():
    first = get_pseudonymous_employee_id(125, TEST_SECRET)
    second = get_pseudonymous_employee_id(125, TEST_SECRET)

    assert first == second


def test_different_employees_generate_different_ids():
    first = get_pseudonymous_employee_id(125, TEST_SECRET)
    second = get_pseudonymous_employee_id(126, TEST_SECRET)

    assert first != second


def test_pseudonymous_id_has_expected_format():
    result = get_pseudonymous_employee_id(125, TEST_SECRET)

    assert result.startswith("EMP-")
    assert len(result) == 68


def test_original_employee_id_is_not_returned():
    result = get_pseudonymous_employee_id(125, TEST_SECRET)

    assert result != "125"
assert result.startswith("EMP-")


def test_different_secrets_generate_different_ids():
    first = get_pseudonymous_employee_id(125, "secret-one")
    second = get_pseudonymous_employee_id(125, "secret-two")

    assert first != second


def test_missing_secret_raises_error(monkeypatch):
    monkeypatch.delenv(
        "GROUP5_PSEUDONYMIZATION_SECRET",
        raising=False,
    )

    with pytest.raises(RuntimeError):
        get_pseudonymous_employee_id(125)


def test_empty_employee_id_is_rejected():
    with pytest.raises(ValueError):
        get_pseudonymous_employee_id("", TEST_SECRET)
