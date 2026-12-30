"""add status tracking to external expert requests (Group 6, US-S3-03)

Revision ID: c2f7b4d6e8a0
Revises: b1e6a3c5d7f9
Create Date: 2026-12-26
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c2f7b4d6e8a0"
down_revision: Union[str, Sequence[str], None] = "b1e6a3c5d7f9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("external_expert_requests", sa.Column("rejection_reason", sa.Text(), nullable=True))
    op.add_column("external_expert_requests", sa.Column("status_checked_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("external_expert_requests", "status_checked_at")
    op.drop_column("external_expert_requests", "rejection_reason")