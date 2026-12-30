"""add external expert requests (Group 6, US-S3-02)

Revision ID: b1e6a3c5d7f9
Revises: 6c9282bcd44d
Create Date: 2026-12-26
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b1e6a3c5d7f9"
down_revision: Union[str, Sequence[str], None] = "6c9282bcd44d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "external_expert_requests",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("created_by_employee_id", sa.Integer(), nullable=False),
        sa.Column("gap_reference", sa.String(length=60), nullable=False),
        sa.Column("position_no", sa.Integer(), nullable=False),
        sa.Column("source_reference", sa.String(length=100), nullable=False),
        sa.Column("role_id", sa.String(length=100), nullable=False),
        sa.Column("role_name", sa.String(length=200), nullable=True),
        sa.Column("seniority_level", sa.String(length=10), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("fte", sa.Numeric(3, 2), nullable=False),
        sa.Column("volume_person_days", sa.Numeric(8, 2), nullable=False),
        sa.Column("response_deadline", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("group6_request_id", sa.String(length=64), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by_employee_id"], ["employees.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_reference"),
        sa.UniqueConstraint("group6_request_id"),
    )
    op.create_index(op.f("ix_external_expert_requests_id"), "external_expert_requests", ["id"], unique=False)
    op.create_index(op.f("ix_external_expert_requests_team_id"), "external_expert_requests", ["team_id"], unique=False)
    op.create_index(op.f("ix_external_expert_requests_gap_reference"), "external_expert_requests", ["gap_reference"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_external_expert_requests_gap_reference"), table_name="external_expert_requests")
    op.drop_index(op.f("ix_external_expert_requests_team_id"), table_name="external_expert_requests")
    op.drop_index(op.f("ix_external_expert_requests_id"), table_name="external_expert_requests")
    op.drop_table("external_expert_requests")
