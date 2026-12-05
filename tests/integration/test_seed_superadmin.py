# File: tests/integration/test_seed_superadmin.py (file baru)
import pytest
from app.models.member import Member
from app.models.role import Role, user_roles
from scripts.seed_superadmin import create_superadmin

@pytest.mark.integration
@pytest.mark.bootstrap
def test_create_superadmin_success(db_session):
    user = create_superadmin(
        db_session,
        username="admin-bootstrap",
        password="SuperStrongPassword123!",
        confirmation="SuperStrongPassword123!",
    )

    assert user.id is not None
    assert user.hashed_password != "SuperStrongPassword123!"

    superadmin_role = db_session.query(Role).filter(Role.code == "SUPERADMIN").one()
    link = db_session.execute(
        user_roles.select().where(
            user_roles.c.user_id == user.id,
            user_roles.c.role_id == superadmin_role.id,
        )
    ).first()
    assert link is not None
    assert db_session.query(Member).count() == 0

@pytest.mark.integration
@pytest.mark.bootstrap
def test_create_superadmin_rejects_duplicate_username(db_session):
    create_superadmin(
        db_session,
        username="admin-dup",
        password="SuperStrongPassword123!",
        confirmation="SuperStrongPassword123!",
    )

    with pytest.raises(RuntimeError, match="sudah digunakan"):
        create_superadmin(
            db_session,
            username="admin-dup",
            password="SuperStrongPassword123!",
            confirmation="SuperStrongPassword123!",
        )

@pytest.mark.integration
@pytest.mark.bootstrap
def test_create_superadmin_validates_password(db_session):
    # Password kurang dari 12 karakter
    with pytest.raises(ValueError, match="minimal 12 karakter"):
        create_superadmin(
            db_session,
            username="admin-short-pw",
            password="pendek123",
            confirmation="pendek123",
        )

    # Konfirmasi password tidak cocok
    with pytest.raises(ValueError, match="tidak cocok"):
        create_superadmin(
            db_session,
            username="admin-mismatch-pw",
            password="SuperStrongPassword123!",
            confirmation="BerbedaPassword123!",
        )