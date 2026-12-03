"""convert member status to enum

Revision ID: 61ece111fb42
Revises: 3f5d43aee1b7
Create Date: 2026-12-03 23:47:40.286870

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '61ece111fb42'
down_revision: Union[str, Sequence[str], None] = '3f5d43aee1b7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# alembic/versions/xxxx_convert_member_status_to_enum.py
def upgrade():
    member_status_enum = sa.Enum("PENDING", "ACTIVE", "REJECTED", name="member_status_enum")
    member_status_enum.create(op.get_bind(), checkfirst=True)
    op.execute(
        "ALTER TABLE members ALTER COLUMN status TYPE member_status_enum "
        "USING status::member_status_enum"
    )

def downgrade() -> None:
    op.execute(
        "ALTER TABLE members ALTER COLUMN status TYPE VARCHAR(20) USING status::text"
    )
    sa.Enum(name="member_status_enum").drop(op.get_bind(), checkfirst=True)
