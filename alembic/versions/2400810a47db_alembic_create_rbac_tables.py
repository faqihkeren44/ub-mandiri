"""alembic create rbac tables

Revision ID: 2400810a47db
Revises: bfe617c4f5e2
Create Date: 2026-12-03 23:04:49.494352

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '2400810a47db'
down_revision: Union[str, Sequence[str], None] = 'bfe617c4f5e2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("username", sa.String(50), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "roles",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("code", sa.String(30), nullable=False, unique=True),
        sa.Column("name", sa.String(100), nullable=False),
    )
    op.create_table(
        "permissions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("code", sa.String(50), nullable=False, unique=True),
        sa.Column("name", sa.String(100), nullable=False),
    )
    op.create_table(
        "user_roles",
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("role_id", sa.Integer, sa.ForeignKey("roles.id"), primary_key=True),
    )
    op.create_table(
        "role_permissions",
        sa.Column("role_id", sa.Integer, sa.ForeignKey("roles.id"), primary_key=True),
        sa.Column("permission_id", sa.Integer, sa.ForeignKey("permissions.id"), primary_key=True),
    )

    roles_table = sa.table("roles", sa.column("id", sa.Integer), sa.column("code", sa.String), sa.column("name", sa.String))
    op.bulk_insert(roles_table, [
        {"id": 1, "code": "SUPERADMIN", "name": "Superadmin"},
        {"id": 2, "code": "ANGGOTA", "name": "Anggota"},
    ])

    permissions_table = sa.table(
        "permissions", sa.column("id", sa.Integer), sa.column("code", sa.String), sa.column("name", sa.String)
    )
    op.bulk_insert(permissions_table, [
        {"id": 1, "code": "members.view_pending", "name": "Melihat anggota berstatus pending"},
        {"id": 2, "code": "members.approve", "name": "Menyetujui pendaftaran anggota"},
        {"id": 3, "code": "members.reject", "name": "Menolak pendaftaran anggota"},
    ])

    role_permissions_table = sa.table(
        "role_permissions", sa.column("role_id", sa.Integer), sa.column("permission_id", sa.Integer)
    )
    op.bulk_insert(role_permissions_table, [
        {"role_id": 1, "permission_id": 1},  # SUPERADMIN dapat ketiga permission
        {"role_id": 1, "permission_id": 2},
        {"role_id": 1, "permission_id": 3},
    ])


def downgrade() -> None:
    op.drop_table("role_permissions")
    op.drop_table("user_roles")
    op.drop_table("permissions")
    op.drop_table("roles")
    op.drop_table("users")