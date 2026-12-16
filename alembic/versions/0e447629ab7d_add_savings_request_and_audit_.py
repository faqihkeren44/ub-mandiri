"""add savings request and audit permissions

Revision ID: 0e447629ab7d
Revises: f281a0e657ad
Create Date: 2026-12-16 12:56:46.806373

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0e447629ab7d'
down_revision: Union[str, Sequence[str], None] = 'f281a0e657ad'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


NEW_PERMISSIONS = [
    ("savings.deposit_own", "Mengajukan setoran atas rekening sendiri"),
    ("savings.withdraw_own", "Mengajukan penarikan atas rekening sendiri"),
    ("savings.view_requests", "Melihat antrean pengajuan transaksi simpanan"),
    ("savings.approve", "Menyetujui pengajuan transaksi simpanan"),
    ("savings.reject", "Menolak pengajuan transaksi simpanan"),
    ("audit.view", "Melihat audit log"),
]

GRANTS = {
    "ANGGOTA": ["savings.deposit_own", "savings.withdraw_own"],
    "SUPERADMIN": ["savings.view_requests", "savings.approve", "savings.reject", "audit.view"],
}


def upgrade() -> None:
    # Majukan sequence supaya INSERT tanpa id tidak bentrok dengan id eksplisit migration lama.
    op.execute(
        "SELECT setval(pg_get_serial_sequence('permissions', 'id'), "
        "(SELECT COALESCE(MAX(id), 1) FROM permissions))"
    )

    conn = op.get_bind()
    for code, name in NEW_PERMISSIONS:
        conn.execute(
            sa.text("INSERT INTO permissions (code, name) VALUES (:code, :name) ON CONFLICT (code) DO NOTHING"),
            {"code": code, "name": name},
        )
    for role_code, perm_codes in GRANTS.items():
        for perm_code in perm_codes:
            conn.execute(
                sa.text(
                    "INSERT INTO role_permissions (role_id, permission_id) "
                    "SELECT r.id, p.id FROM roles r, permissions p "
                    "WHERE r.code = :role AND p.code = :perm ON CONFLICT DO NOTHING"
                ),
                {"role": role_code, "perm": perm_code},
            )


def downgrade() -> None:
    conn = op.get_bind()
    codes = [code for code, _ in NEW_PERMISSIONS]
    conn.execute(
        sa.text("DELETE FROM role_permissions WHERE permission_id IN (SELECT id FROM permissions WHERE code = ANY(:codes))"),
        {"codes": codes},
    )
    conn.execute(sa.text("DELETE FROM permissions WHERE code = ANY(:codes)"), {"codes": codes})