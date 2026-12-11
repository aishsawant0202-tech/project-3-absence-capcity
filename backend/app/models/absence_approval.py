"""Team Lead / HR Admin decision on an absence request (Member 3 – Approval Management).

One row per decided request: the unique constraint on absence_request_id makes a second or
conflicting decision impossible, even when two decisions arrive at the same time.
"""

from datetime import datetime
from enum import Enum as PyEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ApprovalDecision(PyEnum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class AbsenceApproval(Base):
    __tablename__ = "absence_approvals"

    __table_args__ = (
        UniqueConstraint("absence_request_id", name="uq_absence_approvals_request"),
        # Open point 3 (agreed): a rejection always has a reason
        CheckConstraint(
            "decision <> 'REJECTED' OR rejection_reason IS NOT NULL",
            name="ck_absence_approvals_rejection_reason",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    absence_request_id: Mapped[int] = mapped_column(
        ForeignKey("absence_requests.id", ondelete="RESTRICT"),
        nullable=False,
    )

    # Who decided: the requester's team lead, or HR Admin (requests of team leads, open point 4)
    approver_employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    decision: Mapped[ApprovalDecision] = mapped_column(
        Enum(ApprovalDecision, name="approval_decision"),
        nullable=False,
    )

    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    approver_comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    # AP-04: substitute before the review and the one finally decided (may be changed by the approver)
    previous_substitute_employee_id: Mapped[int | None] = mapped_column(
        ForeignKey("employees.id", ondelete="RESTRICT"),
        nullable=True,
    )
    final_substitute_employee_id: Mapped[int | None] = mapped_column(
        ForeignKey("employees.id", ondelete="RESTRICT"),
        nullable=True,
    )

    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
