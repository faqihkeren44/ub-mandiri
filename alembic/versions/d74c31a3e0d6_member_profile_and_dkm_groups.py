"""member profile and dkm groups

Revision ID: d74c31a3e0d6
Revises: 409335d6258e
Create Date: 2026-12-27 05:47:32.939864

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd74c31a3e0d6'
down_revision: Union[str, Sequence[str], None] = '409335d6258e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


DKM_NAMES = [
    "DKM DARUSSALAM - Gunung Gede",
    "DKM AL BAROKAH - Pondok Rumput",
    "DKM DARUL HIKMAH - Green Arofah",
    "DKM AR-RAUDHOH - Pakuan",
    "DKM BAITUL IZZA - Tajur",
    "DKM AN-NASHR - Cikaret",
    "DKM AR-ROHMAN - Ciapus",
]

NEW_COLUMNS = [
    ("registration_code", sa.String(20)),
    ("family_card_number", sa.String(16)),
    ("birth_place", sa.String(100)),
    ("birth_date", sa.Date()),
    ("spouse_name", sa.String(100)),
    ("occupation", sa.String(100)),
    ("dkm_group_id", sa.Integer()),
    ("address", sa.String(500)),
    ("phone_number", sa.String(20)),
    ("consented_at", sa.DateTime(timezone=True)),
]


def upgrade() -> None:
    dkm = op.create_table(
        "dkm_groups",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
    )
    # Tanpa id eksplisit, supaya sequence tetap benar
    op.bulk_insert(dkm, [{"name": name} for name in DKM_NAMES])

    for name, type_ in NEW_COLUMNS:
        op.add_column("members", sa.Column(name, type_, nullable=True))

    op.create_foreign_key("fk_members_dkm_group", "members", "dkm_groups", ["dkm_group_id"], ["id"])
    op.create_unique_constraint("uq_members_registration_code", "members", ["registration_code"])
    op.create_unique_constraint("uq_members_user_id", "members", ["user_id"])


def downgrade() -> None:
    op.drop_constraint("uq_members_user_id", "members", type_="unique")
    op.drop_constraint("uq_members_registration_code", "members", type_="unique")
    op.drop_constraint("fk_members_dkm_group", "members", type_="foreignkey")
    for name, _type in reversed(NEW_COLUMNS):
        op.drop_column("members", name)
    op.drop_table("dkm_groups")