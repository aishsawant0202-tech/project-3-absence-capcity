"""add doctor's note setting to absence types and medical_certificates table (US-E11)

Revision ID: d4f7a2b8c9e1
Revises: e5b2c8d1a9f6
Create Date: 2026-12-18
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d4f7a2b8c9e1"
down_revision: Union[str, Sequence[str], None] = "e5b2c8d1a9f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "absence_types",
        sa.Column("medical_certificate_after_days", sa.Integer(), nullable=True),
    )
    op.create_table(
        "medical_certificates",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("absence_request_id", sa.Integer(), nullable=False),
        sa.Column("confirmed_by_employee_id", sa.Integer(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["absence_request_id"], ["absence_requests.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["confirmed_by_employee_id"], ["employees.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("absence_request_id", name="uq_medical_certificates_request"),
    )
    op.create_index(op.f("ix_medical_certificates_id"), "medical_certificates", ["id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_medical_certificates_id"), table_name="medical_certificates")
    op.drop_table("medical_certificates")
    op.drop_column("absence_types", "medical_certificate_after_days")
