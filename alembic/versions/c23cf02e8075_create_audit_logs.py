"""create audit logs

Revision ID: c23cf02e8075
Revises: 61ece111fb42
Create Date: 2026-12-03 23:53:09.724843

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c23cf02e8075'
down_revision: Union[str, Sequence[str], None] = '61ece111fb42'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("entity", sa.String(50), nullable=False),
        sa.Column("entity_id", sa.Integer, nullable=False),
        sa.Column("old_value", sa.JSON, nullable=True),
        sa.Column("new_value", sa.JSON, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    # Index komposit: query audit log hampir selalu difilter per entity + entity_id
    # ("tampilkan riwayat perubahan anggota #42"), jadi index ini jauh lebih
    # berguna daripada index tunggal di masing-masing kolom.
    op.create_index("ix_audit_logs_entity", "audit_logs", ["entity", "entity_id"])

def downgrade() -> None:
    op.drop_index("ix_audit_logs_entity", table_name="audit_logs")
    op.drop_table("audit_logs")
