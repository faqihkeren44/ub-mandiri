"""add deleted at to member.py

Revision ID: ed4ab7051727
Revises: 226ffef5d407
Create Date: 2026-12-04 00:03:21.424645

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ed4ab7051727'
down_revision: Union[str, Sequence[str], None] = '226ffef5d407'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.add_column("members", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))

def downgrade() -> None:
    op.drop_column("members", "deleted_at")
