"""add_savings_permissions

Revision ID: 34b47e055d06
Revises: ed4ab7051727
Create Date: 2026-12-12 05:29:30.026293

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '34b47e055d06'
down_revision: Union[str, Sequence[str], None] = 'ed4ab7051727'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    permissions_table = sa.table(
        'permissions', sa.column('id', sa.Integer), sa.column('code', sa.String), sa.column('name', sa.String)
    )
    op.bulk_insert(permissions_table, [
        {'id': 4, 'code': 'savings.view_own', 'name': 'Melihat saldo dan riwayat sendiri'},
        {'id': 5, 'code': 'savings.view_all', 'name': 'Melihat saldo dan riwayat semua anggota'},
        {'id': 6, 'code': 'savings.deposit', 'name': 'Mencatat transaksi setor'},
        {'id': 7, 'code': 'savings.withdraw', 'name': 'Mencatat transaksi tarik'},
    ])
    role_permissions_table = sa.table(
        'role_permissions', sa.column('role_id', sa.Integer), sa.column('permission_id', sa.Integer)
    )
    op.bulk_insert(role_permissions_table, [
        {'role_id': 1, 'permission_id': 4},
        {'role_id': 1, 'permission_id': 5},
        {'role_id': 1, 'permission_id': 6},
        {'role_id': 1, 'permission_id': 7},
    ])


def downgrade():
    op.execute('DELETE FROM role_permissions WHERE permission_id IN (4,5,6,7)')
    op.execute('DELETE FROM permissions WHERE id IN (4,5,6,7)')