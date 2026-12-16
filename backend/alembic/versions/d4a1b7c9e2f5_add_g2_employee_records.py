"""add g2 employee records table

Revision ID: d4a1b7c9e2f5
Revises: c3d9e1f2a7b4
Create Date: 2026-12-17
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
        "g2_employee_records",
        sa.Column("person_id", sa.String(length=50), primary_key=True),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("g2_employee_records")
