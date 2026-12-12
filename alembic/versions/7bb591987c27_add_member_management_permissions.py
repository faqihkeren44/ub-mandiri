"""add_member_management_permissions

Revision ID: 7bb591987c27
Revises: 34b47e055d06
Create Date: 2026-12-12 16:33:44.417144

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7bb591987c27'
down_revision: Union[str, Sequence[str], None] = '34b47e055d06'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    permissions_table = sa.table(
        "permissions", sa.column("id", sa.Integer), sa.column("code", sa.String), sa.column("name", sa.String)
    )
    op.bulk_insert(permissions_table, [
        {"id": 8, "code": "members.view_all", "name": "Melihat profil dan daftar semua anggota"},
        {"id": 9, "code": "members.delete", "name": "Menghapus (soft delete) data anggota"},
    ])
    role_permissions_table = sa.table(
        "role_permissions", sa.column("role_id", sa.Integer), sa.column("permission_id", sa.Integer)
    )
    op.bulk_insert(role_permissions_table, [
        {"role_id": 1, "permission_id": 8},  # SUPERADMIN
        {"role_id": 1, "permission_id": 9},
    ])

def downgrade():
    op.execute("DELETE FROM role_permissions WHERE permission_id IN (8, 9)")
    op.execute("DELETE FROM permissions WHERE id IN (8, 9)")