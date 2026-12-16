"""add g2 new employee events table

Revision ID: d4a1b7c9e2f5
Revises: c3d9e1f2a7b4
Create Date: 2026-12-16
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d4a1b7c9e2f5"
down_revision: Union[str, Sequence[str], None] = "c3d9e1f2a7b4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "g2_new_employee_events",
        sa.Column("event_id", sa.Uuid(), primary_key=True),
        sa.Column("employee_ref", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=True),
        sa.Column("department", sa.String(length=200), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("vacation_days_per_year", sa.Integer(), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(
        "ix_g2_new_employee_events_employee_ref", "g2_new_employee_events", ["employee_ref"]
    )


def downgrade() -> None:
    op.drop_index("ix_g2_new_employee_events_employee_ref", table_name="g2_new_employee_events")
    op.drop_table("g2_new_employee_events")
