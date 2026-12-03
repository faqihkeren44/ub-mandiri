"""link members to users

Revision ID: 3f5d43aee1b7
Revises: 2400810a47db
Create Date: 2026-12-03 23:07:30.843924

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3f5d43aee1b7'
down_revision: Union[str, Sequence[str], None] = '2400810a47db'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    # members belum punya baris, jadi aman menambah FK wajib langsung dalam satu langkah
    op.add_column(
        "members",
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
    )
    op.drop_column("members", "hashed_password")
    op.drop_table("admins")

def downgrade() -> None:
    op.add_column("members", sa.Column("hashed_password", sa.String(255), nullable=True))
    op.drop_column("members", "user_id")
    op.create_table(
        "admins",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("username", sa.String(50), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
