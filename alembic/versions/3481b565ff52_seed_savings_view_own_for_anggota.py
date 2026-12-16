"""seed savings.view_own for ANGGOTA

Revision ID: 3481b565ff52
Revises: 7bb591987c27
Create Date: 2026-12-16 12:49:40.754534

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3481b565ff52'
down_revision: Union[str, Sequence[str], None] = '7bb591987c27'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    found = conn.execute(sa.text(
        "SELECT "
        "(SELECT COUNT(*) FROM roles WHERE code = 'ANGGOTA') AS role_count, "
        "(SELECT COUNT(*) FROM permissions WHERE code = 'savings.view_own') AS perm_count"
    )).one()
    if not found.role_count or not found.perm_count:
        raise RuntimeError(
            "Role ANGGOTA atau permission savings.view_own belum ada. "
            "Jalankan migration RBAC (Fase 2A) dan permission savings (Fase 3 Langkah 2) lebih dulu."
        )

    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r, permissions p
        WHERE r.code = 'ANGGOTA' AND p.code = 'savings.view_own'
        ON CONFLICT DO NOTHING
    """)


def downgrade() -> None:
    op.execute("""
        DELETE FROM role_permissions
        WHERE role_id = (SELECT id FROM roles WHERE code = 'ANGGOTA')
          AND permission_id = (SELECT id FROM permissions WHERE code = 'savings.view_own')
    """)