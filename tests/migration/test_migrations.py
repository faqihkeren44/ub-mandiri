# File: tests/migration/test_migrations.py (file baru)
import pytest
from sqlalchemy import inspect, text
from app.core.database import engine

@pytest.mark.migration
def test_migration_schema_and_rbac_seed_data(db_session):
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())

    expected_tables = {
        "users",
        "roles",
        "permissions",
        "user_roles",
        "role_permissions",
        "members",
        "audit_logs",
        "member_number_counters",
    }
    assert expected_tables.issubset(tables)
    assert "admins" not in tables

    roles = {
        row[0]
        for row in db_session.execute(text("SELECT code FROM roles")).fetchall()
    }
    assert {"SUPERADMIN", "ANGGOTA"}.issubset(roles)

    permissions = {
        row[0]
        for row in db_session.execute(
            text("SELECT code FROM permissions")
        ).fetchall()
    }
    assert {
        "members.view_pending",
        "members.approve",
        "members.reject",
    }.issubset(permissions)

    superadmin_perms = {
        row[0]
        for row in db_session.execute(
            text(
                """
                SELECT p.code
                FROM role_permissions rp
                JOIN roles r ON r.id = rp.role_id
                JOIN permissions p ON p.id = rp.permission_id
                WHERE r.code = 'SUPERADMIN'
                """
            )
        ).fetchall()
    }
    assert {
        "members.view_pending",
        "members.approve",
        "members.reject",
    }.issubset(superadmin_perms)

    user_count = db_session.execute(text("SELECT COUNT(*) FROM users")).scalar()
    member_count = db_session.execute(text("SELECT COUNT(*) FROM members")).scalar()
    assert user_count == 0
    assert member_count == 0