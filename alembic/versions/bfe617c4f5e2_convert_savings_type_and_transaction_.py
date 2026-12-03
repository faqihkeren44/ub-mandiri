"""convert savings_type and transaction_type to enum

Revision ID: bfe617c4f5e2
Revises: 22e95e5b5546
Create Date: 2026-12-03 17:20:09.237064

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'bfe617c4f5e2'
down_revision: Union[str, Sequence[str], None] = '22e95e5b5546'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    savings_type_enum = sa.Enum("POKOK", "WAJIB", "SUKARELA", name="savings_type_enum")
    transaction_type_enum = sa.Enum("DEPOSIT", "WITHDRAWAL", name="transaction_type_enum")
    savings_type_enum.create(op.get_bind(), checkfirst=True)
    transaction_type_enum.create(op.get_bind(), checkfirst=True)

    op.execute(
        "ALTER TABLE savings_records ALTER COLUMN savings_type TYPE savings_type_enum "
        "USING savings_type::savings_type_enum"
    )
    op.execute(
        "ALTER TABLE savings_records ALTER COLUMN transaction_type TYPE transaction_type_enum "
        "USING transaction_type::transaction_type_enum"
    )


def downgrade():
    op.execute(
        "ALTER TABLE savings_records ALTER COLUMN savings_type TYPE VARCHAR "
        "USING savings_type::text"
    )

    op.execute(
        "ALTER TABLE savings_records ALTER COLUMN transaction_type TYPE VARCHAR "
        "USING transaction_type::text"
    )

    sa.Enum(
        "POKOK", "WAJIB", "SUKARELA",
        name="savings_type_enum"
    ).drop(op.get_bind(), checkfirst=True)

    sa.Enum(
        "DEPOSIT", "WITHDRAWAL",
        name="transaction_type_enum"
    ).drop(op.get_bind(), checkfirst=True)