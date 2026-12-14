"""add entitlement history table

Revision ID: c3d9e1f2a7b4
Revises: 27233762a3d7
Create Date: 2026-12-14 19:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c3d9e1f2a7b4'
down_revision: Union[str, Sequence[str], None] = '27233762a3d7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create the entitlement_history table (US-E06)."""
    op.create_table(
        "entitlement_history",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("entitlement_id", sa.Integer(), nullable=False),
        sa.Column("change_type", sa.String(length=30), nullable=False),
        sa.Column("amount", sa.Numeric(precision=5, scale=1), nullable=False),
        sa.Column("old_value", sa.Numeric(precision=5, scale=1), nullable=False),
        sa.Column("new_value", sa.Numeric(precision=5, scale=1), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("changed_by_employee_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["entitlement_id"], ["absence_entitlements.id"]),
        sa.ForeignKeyConstraint(["changed_by_employee_id"], ["employees.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_entitlement_history_id"), "entitlement_history", ["id"], unique=False)
    op.create_index(op.f("ix_entitlement_history_entitlement_id"), "entitlement_history", ["entitlement_id"], unique=False)


def downgrade() -> None:
    """Remove the entitlement_history table."""
    op.drop_index(op.f("ix_entitlement_history_entitlement_id"), table_name="entitlement_history")
    op.drop_index(op.f("ix_entitlement_history_id"), table_name="entitlement_history")
    op.drop_table("entitlement_history")
