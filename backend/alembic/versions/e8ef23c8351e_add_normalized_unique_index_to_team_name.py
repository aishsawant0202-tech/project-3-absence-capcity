"""add normalized unique index to team name

Revision ID: e8ef23c8351e
Revises: faae4c49a640
Create Date: 2026-11-29 13:15:46.862053

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e8ef23c8351e'
down_revision: Union[str, Sequence[str], None] = 'faae4c49a640'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_index(
        "uq_teams_name_normalized",
        "teams",
        [sa.text("lower(trim(name))")],
        unique=True,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        "uq_teams_name_normalized",
        table_name="teams",
    )

