"""create member number counter

Revision ID: 226ffef5d407
Revises: c23cf02e8075
Create Date: 2026-12-04 00:00:02.379870

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '226ffef5d407'
down_revision: Union[str, Sequence[str], None] = 'c23cf02e8075'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.create_table(
        "member_number_counters",
        sa.Column("year", sa.Integer, primary_key=True),
        sa.Column("last_number", sa.Integer, nullable=False, server_default="0"),
    )

def downgrade() -> None:
    op.drop_table("member_number_counters")
