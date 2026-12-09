"""add affects_capacity to absence types

Revision ID: 66e4e0ae1321
Revises: 5ea545e8f61e
Create Date: 2026-12-09 19:33:24.621070
from app.dependencies import CurrentUser, get_current_user, require_role
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '66e4e0ae1321'
down_revision: Union[str, Sequence[str], None] = '5ea545e8f61e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add the affects_capacity rule to absence types (US-E01)."""
    op.add_column(
        "absence_types",
        sa.Column(
            "affects_capacity",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    """Remove the affects_capacity rule from absence types."""
    op.drop_column("absence_types", "affects_capacity")