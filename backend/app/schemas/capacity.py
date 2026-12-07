
"""Response schemas for team capacity APIs."""

from decimal import Decimal

from pydantic import Field

from app.schemas.team import CamelModel


class TeamCapacityRead(CamelModel):
    """Baseline capacity summary for a team."""

    team_id: int
    team_name: str
    min_required_fte: Decimal = Field(examples=[5.0])
    assigned_fte: Decimal = Field(examples=[4.0])
    capacity_gap_fte: Decimal = Field(examples=[-1.0])
    active_employee_count: int
