from app.models import (
    AbsenceRequest,
    AbsenceRequestStatus,
    AbsenceType,
)
from app.services.capacity_service import get_team_approved_absences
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

@pytest.fixture
def absence_type(db):
    absence = AbsenceType(
        code="VACATION",
        name="Vacation",
    )
    db.add(absence)
    db.commit()
    db.refresh(absence)
    return absence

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


def create_absence(
    db,
    employee_id,
    absence_type_id,
    start_date,
    end_date,
    status=AbsenceRequestStatus.APPROVED,
):
    absence = AbsenceRequest(
        employee_id=employee_id,
        absence_type_id=absence_type_id,
        start_date=start_date,
        end_date=end_date,
        status=status,
    )
    db.add(absence)
    db.commit()
    db.refresh(absence)
    return absence


def test_retrieves_approved_absences_for_team(
    db, capacity_team, make_employee, absence_type
):
    employee = make_employee(team_id=capacity_team.id)

    approved = create_absence(
        db,
        employee.id,
        absence_type.id,
        date(2026, 12, 8),
        date(2026, 12, 10),
    )

    result = get_team_approved_absences(
        db,
        capacity_team.id,
        date(2026, 12, 1),
        date(2026, 12, 31),
    )

    assert len(result) == 1
    assert result[0].id == approved.id
    assert result[0].employee_id == employee.id


def test_excludes_non_approved_absences(
    db, capacity_team, make_employee, absence_type
):
    employee = make_employee(team_id=capacity_team.id)

    for status in [
        AbsenceRequestStatus.PENDING,
        AbsenceRequestStatus.REJECTED,
        AbsenceRequestStatus.CANCELLED,
    ]:
        create_absence(
            db,
            employee.id,
            absence_type.id,
            date(2026, 12, 8),
            date(2026, 12, 10),
            status,
        )

    result = get_team_approved_absences(
        db,
        capacity_team.id,
        date(2026, 12, 1),
        date(2026, 12, 31),
    )

    assert result == []


def test_excludes_absences_belonging_to_another_team(
    db, capacity_team, make_employee, absence_type
):
    other_team = Team(
        name="Other Capacity Team",
        min_required_fte=Decimal("1.00"),
    )
    db.add(other_team)
    db.commit()
    db.refresh(other_team)

    employee = make_employee(team_id=other_team.id)

    create_absence(
        db,
        employee.id,
        absence_type.id,
        date(2026, 12, 8),
        date(2026, 12, 10),
    )

    result = get_team_approved_absences(
        db,
        capacity_team.id,
        date(2026, 12, 1),
        date(2026, 12, 31),
    )

    assert result == []


def test_includes_absence_starting_before_period(
    db, capacity_team, make_employee, absence_type
):
    employee = make_employee(team_id=capacity_team.id)

    create_absence(
        db,
        employee.id,
        absence_type.id,
        date(2026, 11, 28),
        date(2026, 12, 5),
    )

    result = get_team_approved_absences(
        db,
        capacity_team.id,
        date(2026, 12, 1),
        date(2026, 12, 10),
    )

    assert len(result) == 1


def test_includes_absence_ending_after_period(
    db, capacity_team, make_employee, absence_type
):
    employee = make_employee(team_id=capacity_team.id)

    create_absence(
        db,
        employee.id,
        absence_type.id,
        date(2026, 12, 8),
        date(2026, 12, 15),
    )

    result = get_team_approved_absences(
        db,
        capacity_team.id,
        date(2026, 12, 1),
        date(2026, 12, 10),
    )

    assert len(result) == 1


def test_excludes_absences_outside_requested_period(
    db, capacity_team, make_employee, absence_type
):
    employee = make_employee(team_id=capacity_team.id)

    create_absence(
        db,
        employee.id,
        absence_type.id,
        date(2026, 11, 1),
        date(2026, 11, 5),
    )

    result = get_team_approved_absences(
        db,
        capacity_team.id,
        date(2026, 12, 1),
        date(2026, 12, 31),
    )

    assert result == []


def test_returns_empty_list_when_no_approved_absences(
    db, capacity_team
):
    result = get_team_approved_absences(
        db,
        capacity_team.id,
        date(2026, 12, 1),
        date(2026, 12, 31),
    )

    assert result == []


def test_unknown_team_raises_not_found_for_absences(db):
    with pytest.raises(ApiError) as exc_info:
        get_team_approved_absences(
            db,
            999,
            date(2026, 12, 1),
            date(2026, 12, 31),
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.code == "NOT_FOUND"


def test_invalid_date_range_raises_validation_error(
    db, capacity_team
):
    with pytest.raises(ApiError) as exc_info:
        get_team_approved_absences(
            db,
            capacity_team.id,
            date(2026, 12, 31),
            date(2026, 12, 1),
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.code == "VALIDATION_ERROR"
