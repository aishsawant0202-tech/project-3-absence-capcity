"""add external experts and Group 6 events (US-S3-01)

Revision ID: d4a9c6e8f0b2
Revises: c2f7b4d6e8a0
Create Date: 2026-12-30
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d4a9c6e8f0b2"
down_revision: Union[str, Sequence[str], None] = "c2f7b4d6e8a0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "external_experts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("request_id", sa.Integer(), nullable=False),
        sa.Column("group6_request_id", sa.String(length=64), nullable=False),
        sa.Column("order_id", sa.String(length=64), nullable=False),
        sa.Column("expert_id", sa.String(length=100), nullable=True),
        sa.Column("role_id", sa.String(length=100), nullable=True),
        sa.Column("role_name", sa.String(length=200), nullable=True),
        sa.Column("seniority_level", sa.String(length=10), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("fte", sa.Numeric(precision=3, scale=2), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("last_event_type", sa.String(length=60), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["request_id"], ["external_expert_requests.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("order_id"),
    )
    op.create_index(op.f("ix_external_experts_id"), "external_experts", ["id"], unique=False)
    op.create_index(op.f("ix_external_experts_team_id"), "external_experts", ["team_id"], unique=False)

    op.create_table(
        "group6_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("feed_id", sa.Integer(), nullable=True),
        sa.Column("event_id", sa.String(length=64), nullable=True),
        sa.Column("event_type", sa.String(length=60), nullable=False),
        sa.Column("idempotency_key", sa.String(length=200), nullable=True),
        sa.Column("group6_request_id", sa.String(length=64), nullable=True),
        sa.Column("result", sa.String(length=20), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("feed_id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index(op.f("ix_group6_events_id"), "group6_events", ["id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_group6_events_id"), table_name="group6_events")
    op.drop_table("group6_events")
    op.drop_index(op.f("ix_external_experts_team_id"), table_name="external_experts")
    op.drop_index(op.f("ix_external_experts_id"), table_name="external_experts")
    op.drop_table("external_experts")