"""add medical_certificate_files table (US-E11: employee uploads a doctor's note)

Revision ID: a9c3e5f7b1d2
Revises: f6a1c2d3e4b5
Create Date: 2026-12-18
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a9c3e5f7b1d2"
down_revision: Union[str, Sequence[str], None] = "f6a1c2d3e4b5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "medical_certificate_files",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("absence_request_id", sa.Integer(), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=100), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("uploaded_by_employee_id", sa.Integer(), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["absence_request_id"], ["absence_requests.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["uploaded_by_employee_id"], ["employees.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("absence_request_id", name="uq_medical_certificate_files_request"),
    )
    op.create_index(op.f("ix_medical_certificate_files_id"), "medical_certificate_files", ["id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_medical_certificate_files_id"), table_name="medical_certificate_files")
    op.drop_table("medical_certificate_files")
