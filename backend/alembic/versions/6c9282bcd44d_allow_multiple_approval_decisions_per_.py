"""allow multiple approval decisions per absence request

Revision ID: 6c9282bcd44d
Revises: a9c3e5f7b1d2
"""

from typing import Sequence, Union

from alembic import op

revision: str = "6c9282bcd44d"
down_revision: Union[str, Sequence[str], None] = "a9c3e5f7b1d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint(
        "uq_absence_approvals_request",
        "absence_approvals",
        type_="unique",
    )


def downgrade() -> None:
    op.create_unique_constraint(
        "uq_absence_approvals_request",
        "absence_approvals",
        ["absence_request_id"],
    )