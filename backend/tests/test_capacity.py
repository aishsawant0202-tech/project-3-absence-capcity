
from datetime import date
from decimal import Decimal

import pytest

from app.errors import ApiError
from app.models import (
    Employee,
    EmployeeStatus,
    EmploymentType,
    Team,
)
from app.services.capacity_service import calculate_team_capacity


@pytest.fixture
def capacity_team(db):
    team = Team(
        name="Capacity Test Team",
        min_required_fte=Decimal("2.00"),
    )
    db.add(team)
    db.commit()
    db.refresh(team)
    return team


def test_calculates_baseline_capacity(db, capacity_team, make_employee):
    make_employee(team_id=capacity_team.id)  # 1.00 FTE
    employee = make_employee(team_id=capacity_team.id)
    employee.working_time_share = Decimal("0.80")
    db.commit()

    result = calculate_team_capacity(
        db, capacity_team.id, as_of=date(2026, 12, 6)
    )

    assert result["assigned_fte"] == Decimal("1.80")
    assert result["min_required_fte"] == Decimal("2.00")
    assert result["capacity_gap_fte"] == Decimal("-0.20")
    assert result["active_employee_count"] == 2


def test_excludes_inactive_employees(db, capacity_team, make_employee):
    make_employee(team_id=capacity_team.id)
    make_employee(
        team_id=capacity_team.id,
        status=EmployeeStatus.INACTIVE,
    )

    result = calculate_team_capacity(
        db, capacity_team.id, as_of=date(2026, 12, 6)
    )

    assert result["assigned_fte"] == Decimal("1.00")
    assert result["active_employee_count"] == 1


def test_excludes_employees_who_have_not_started(
    db, capacity_team, make_employee
):
    employee = make_employee(team_id=capacity_team.id)
    employee.start_date = date(2027, 1, 1)
    db.commit()

    result = calculate_team_capacity(
        db, capacity_team.id, as_of=date(2026, 12, 6)
    )

    assert result["assigned_fte"] == Decimal("0.00")
    assert result["active_employee_count"] == 0


def test_excludes_employees_with_expired_contracts(
    db, capacity_team, make_employee
):
    employee = make_employee(team_id=capacity_team.id)
    employee.employment_type = EmploymentType.CONTRACT
    employee.end_date = date(2026, 12, 5)
    db.commit()

    result = calculate_team_capacity(
        db, capacity_team.id, as_of=date(2026, 12, 6)
    )

    assert result["assigned_fte"] == Decimal("0.00")
    assert result["active_employee_count"] == 0


def test_includes_employee_whose_contract_ends_on_calculation_date(
    db, capacity_team, make_employee
):
    employee = make_employee(team_id=capacity_team.id)
    employee.employment_type = EmploymentType.CONTRACT
    employee.end_date = date(2026, 12, 6)
    db.commit()

    result = calculate_team_capacity(
        db, capacity_team.id, as_of=date(2026, 12, 6)
    )

    assert result["assigned_fte"] == Decimal("1.00")
    assert result["active_employee_count"] == 1


def test_team_without_eligible_employees_returns_zero(
    db, capacity_team
):
    result = calculate_team_capacity(
        db, capacity_team.id, as_of=date(2026, 12, 6)
    )

    assert result["assigned_fte"] == Decimal("0.00")
    assert result["active_employee_count"] == 0
    assert result["capacity_gap_fte"] == Decimal("-2.00")


def test_unknown_team_raises_not_found(db):
    with pytest.raises(ApiError) as exc_info:
        calculate_team_capacity(
            db, 999, as_of=date(2026, 12, 6)
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.code == "NOT_FOUND"
