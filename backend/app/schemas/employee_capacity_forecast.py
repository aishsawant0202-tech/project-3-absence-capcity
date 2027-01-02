"""Response schemas for Employee Capacity Forecast."""

from datetime import date
from decimal import Decimal

from app.schemas.team import CamelModel


class EmployeeCapacityAbsenceRead(CamelModel):
    """Approved absence and its employee FTE impact."""

    absence_id: int
    employee_id: int
    team_id: int
    status: str
    start_date: date
    end_date: date
    fte_impact: Decimal


class DailyEmployeeCapacityRead(CamelModel):
    """Team capacity impact for one working day."""

    date: date
    baseline_fte: Decimal
    absent_fte: Decimal
    external_fte: Decimal = Decimal("0.00")   # external experts from Group 6 (US-S3-01)
    available_fte: Decimal
    min_required_fte: Decimal
    capacity_gap_fte: Decimal
    active_employee_count: int
    absent_employee_count: int


class EmployeeCapacityForecastRead(CamelModel):
    """Capacity forecast response for a team and date range."""

    contract_version: str = "1.0"
    team_id: int
    period_start: date
    period_end: date
    absences: list[EmployeeCapacityAbsenceRead]
    daily_capacity: list[DailyEmployeeCapacityRead]
class EmployeeCapacityAbsenceV2Read(CamelModel):
    """Approved absence with a pseudonymous employee identifier."""

    absence_id: int
    pseudonymous_employee_id: str
    team_id: int
    status: str
    start_date: date
    end_date: date
    fte_impact: Decimal


class EmployeeCapacityForecastV2Read(CamelModel):
    """Capacity forecast response with pseudonymous employee IDs."""

    contract_version: str = "2.0"
    team_id: int
    period_start: date
    period_end: date
    absences: list[EmployeeCapacityAbsenceV2Read]
    daily_capacity: list[DailyEmployeeCapacityRead]


class Group5TeamCapacityRead(CamelModel):
    """Aggregated capacity report for one team."""

    team_id: int
    daily_capacity: list[DailyEmployeeCapacityRead]


class Group5CapacityReportRead(CamelModel):
    """Aggregate-only capacity report for Group 5."""

    contract_version: str = "3.0"
    period_start: date
    period_end: date
    teams: list[Group5TeamCapacityRead]
