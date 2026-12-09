"""add absence approvals

Revision ID: a7c3d91e5b20
Revises: 66e4e0ae1321
Create Date: 2026-12-09 22:30:00.000000

Member 3 (Approval Management): one decision per absence request, with approver, timestamp,
rejection reason and the substitute before / after the review.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a7c3d91e5b20'
down_revision: Union[str, Sequence[str], None] = '66e4e0ae1321'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'absence_approvals',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('absence_request_id', sa.Integer(), nullable=False),
        sa.Column('approver_employee_id', sa.Integer(), nullable=False),
        sa.Column('decision', sa.Enum('APPROVED', 'REJECTED', name='approval_decision'), nullable=False),
        sa.Column('rejection_reason', sa.Text(), nullable=True),
        sa.Column('approver_comment', sa.Text(), nullable=True),
        sa.Column('previous_substitute_employee_id', sa.Integer(), nullable=True),
        sa.Column('final_substitute_employee_id', sa.Integer(), nullable=True),
        sa.Column('decided_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint(
            "decision <> 'REJECTED' OR rejection_reason IS NOT NULL",
            name='ck_absence_approvals_rejection_reason',
        ),
        sa.ForeignKeyConstraint(['absence_request_id'], ['absence_requests.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['approver_employee_id'], ['employees.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['previous_substitute_employee_id'], ['employees.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['final_substitute_employee_id'], ['employees.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('absence_request_id', name='uq_absence_approvals_request'),
    )
    op.create_index(op.f('ix_absence_approvals_id'), 'absence_approvals', ['id'], unique=False)
    op.create_index(
        op.f('ix_absence_approvals_approver_employee_id'), 'absence_approvals', ['approver_employee_id'], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f('ix_absence_approvals_approver_employee_id'), table_name='absence_approvals')
    op.drop_index(op.f('ix_absence_approvals_id'), table_name='absence_approvals')
    op.drop_table('absence_approvals')
    sa.Enum(name='approval_decision').drop(op.get_bind(), checkfirst=True)
