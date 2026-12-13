"""add blackout periods table

Revision ID: b7e2c4a91f03
Revises: 5ac80c895a3e
Create Date: 2026-12-13 15:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b7e2c4a91f03'
down_revision: Union[str, Sequence[str], None] = '5ac80c895a3e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create the blackout_periods table (US-E07)."""
    op.create_table(
        "blackout_periods",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("end_date >= start_date", name="ck_blackout_dates_order"),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_blackout_periods_id"), "blackout_periods", ["id"], unique=False)
    op.create_index(op.f("ix_blackout_periods_team_id"), "blackout_periods", ["team_id"], unique=False)


def downgrade() -> None:
    """Remove the blackout_periods table."""
    op.drop_index(op.f("ix_blackout_periods_team_id"), table_name="blackout_periods")
    op.drop_index(op.f("ix_blackout_periods_id"), table_name="blackout_periods")
    op.drop_table("blackout_periods")
