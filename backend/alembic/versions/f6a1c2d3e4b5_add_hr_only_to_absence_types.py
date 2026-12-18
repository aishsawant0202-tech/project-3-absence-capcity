"""add hr_only to absence types (US-E08: special leave is approved by HR, not the Team Lead)

Revision ID: f6a1c2d3e4b5
Revises: d4f7a2b8c9e1
Create Date: 2026-12-18
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "f6a1c2d3e4b5"
down_revision: Union[str, Sequence[str], None] = "d4f7a2b8c9e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "absence_types",
        sa.Column("hr_only", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    # Special leave already exists: from now on HR Admin approves it.
    op.execute("UPDATE absence_types SET hr_only = true WHERE code = 'SPECIAL'")


def downgrade() -> None:
    op.drop_column("absence_types", "hr_only")
