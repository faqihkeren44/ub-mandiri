"""seed officer roles

Revision ID: 409335d6258e
Revises: 0e447629ab7d
Create Date: 2026-12-16 19:11:00.487790

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '409335d6258e'
down_revision: Union[str, Sequence[str], None] = '0e447629ab7d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


ROLES = {
    "SEKRETARIS": ("Sekretaris", [
        "members.view_pending", "members.view_all",
        "members.approve", "members.reject", "members.delete",
    ]),
    "BENDAHARA": ("Bendahara", [
        "members.view_all",
        "savings.deposit", "savings.withdraw", "savings.view_all",
        "savings.view_requests", "savings.approve", "savings.reject",
    ]),
    "KETUA_PENGURUS": ("Ketua Pengurus", [
        "members.view_pending", "members.view_all",
        "members.approve", "members.reject", "members.delete",
        "savings.deposit", "savings.withdraw", "savings.view_all",
        "savings.view_requests", "savings.approve", "savings.reject",
        "audit.view",
    ]),
    "PENGAWAS": ("Pengawas", [
        "members.view_pending", "members.view_all",
        "savings.view_all", "savings.view_requests",
        "audit.view",
    ]),
}


def upgrade() -> None:
    conn = op.get_bind()

    needed = sorted({code for _name, perms in ROLES.values() for code in perms})
    found = {
        row[0] for row in conn.execute(
            sa.text("SELECT code FROM permissions WHERE code = ANY(:codes)"), {"codes": needed}
        )
    }
    missing = [code for code in needed if code not in found]
    if missing:
        raise RuntimeError(
            "Permission berikut belum ada: " + ", ".join(missing) +
            ". Jalankan migration Fase 3.2 dan Fase 5.1 lebih dulu."
        )

    # Majukan sequence supaya INSERT tanpa id tidak bentrok dengan id eksplisit migration lama
    op.execute(
        "SELECT setval(pg_get_serial_sequence('roles', 'id'), "
        "(SELECT COALESCE(MAX(id), 1) FROM roles))"
    )

    for role_code, (role_name, perm_codes) in ROLES.items():
        conn.execute(
            sa.text("INSERT INTO roles (code, name) VALUES (:code, :name) ON CONFLICT (code) DO NOTHING"),
            {"code": role_code, "name": role_name},
        )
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
    codes = list(ROLES.keys())
    # PERHATIAN: penugasan role ke user (user_roles) ikut hilang. Downgrade = membatalkan seluruh role ini.
    conn.execute(sa.text(
        "DELETE FROM user_roles WHERE role_id IN (SELECT id FROM roles WHERE code = ANY(:codes))"), {"codes": codes})
    conn.execute(sa.text(
        "DELETE FROM role_permissions WHERE role_id IN (SELECT id FROM roles WHERE code = ANY(:codes))"), {"codes": codes})
    conn.execute(sa.text("DELETE FROM roles WHERE code = ANY(:codes)"), {"codes": codes})