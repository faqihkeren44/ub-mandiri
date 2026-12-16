"""create savings_requests

Revision ID: f281a0e657ad
Revises: 3481b565ff52
Create Date: 2026-12-16 12:53:46.907577

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'f281a0e657ad'
down_revision: Union[str, Sequence[str], None] = '3481b565ff52'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    request_status = postgresql.ENUM("PENDING", "APPROVED", "REJECTED", name="request_status_enum")
    request_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "savings_requests",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("member_id", sa.Integer, sa.ForeignKey("members.id"), nullable=False),
        # savings_type_enum & transaction_type_enum SUDAH ada (Fase 1.5) -> create_type=False
        sa.Column("savings_type", postgresql.ENUM(name="savings_type_enum", create_type=False), nullable=False),
        sa.Column("transaction_type", postgresql.ENUM(name="transaction_type_enum", create_type=False), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("status", postgresql.ENUM(name="request_status_enum", create_type=False),
                  nullable=False, server_default="PENDING"),
        sa.Column("requested_by_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("processed_by_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reject_reason", sa.String(255), nullable=True),
        sa.Column("savings_record_id", sa.Integer, sa.ForeignKey("savings_records.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.CheckConstraint("amount > 0", name="ck_savings_requests_amount_positive"),
    )
    op.create_index("ix_savings_requests_member_id", "savings_requests", ["member_id"])
    op.create_index("ix_savings_requests_status_created", "savings_requests", ["status", "created_at"])


def downgrade() -> None:
    op.drop_table("savings_requests")
    postgresql.ENUM(name="request_status_enum").drop(op.get_bind(), checkfirst=True)