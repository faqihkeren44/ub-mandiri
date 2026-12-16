# app/services/role_service.py
from sqlalchemy.orm import Session
from app.core.exceptions import (
    UserNotFoundError, RoleNotFoundError, RoleAlreadyAssignedError,
    RoleNotAssignedError, LastSuperadminError,
)
from app.repositories import role_repository, user_repository, audit_log_repository

SUPERADMIN_CODE = "SUPERADMIN"


def _load(db: Session, username: str, role_code: str):
    user = user_repository.get_by_username(db, username)
    if user is None:
        raise UserNotFoundError(f"User '{username}' tidak ditemukan")
    role = role_repository.get_by_code(db, role_code)
    if role is None:
        raise RoleNotFoundError(f"Role '{role_code}' tidak ditemukan")
    return user, role


def list_user_roles(db: Session, username: str) -> list[str]:
    user = user_repository.get_by_username(db, username)
    if user is None:
        raise UserNotFoundError(f"User '{username}' tidak ditemukan")
    return role_repository.list_codes_for_user(db, user.id)


def assign_role(db: Session, username: str, role_code: str, actor_user_id: int) -> list[str]:
    try:
        user, role = _load(db, username, role_code)
        before = role_repository.list_codes_for_user(db, user.id)
        if role.code in before:
            raise RoleAlreadyAssignedError(f"User '{username}' sudah memiliki role {role.code}")

        role_repository.add_user_role(db, user.id, role.id)
        db.flush()
        after = role_repository.list_codes_for_user(db, user.id)

        audit_log_repository.create(
            db, user_id=actor_user_id, action="ASSIGN_ROLE", entity="user", entity_id=user.id,
            old_value={"roles": before}, new_value={"roles": after},
        )
        db.commit()
        return after
    except Exception:
        db.rollback()
        raise


def revoke_role(db: Session, username: str, role_code: str, actor_user_id: int) -> list[str]:
    try:
        user, role = _load(db, username, role_code)
        before = role_repository.list_codes_for_user(db, user.id)
        if role.code not in before:
            raise RoleNotAssignedError(f"User '{username}' tidak memiliki role {role.code}")

        # Jaga-jaga terkunci: sistem tidak boleh kehilangan SUPERADMIN terakhir
        if role.code == SUPERADMIN_CODE and role_repository.count_users_with_role(db, role.id) <= 1:
            raise LastSuperadminError("Tidak boleh mencabut SUPERADMIN terakhir")

        role_repository.remove_user_role(db, user.id, role.id)
        db.flush()
        after = role_repository.list_codes_for_user(db, user.id)

        audit_log_repository.create(
            db, user_id=actor_user_id, action="REVOKE_ROLE", entity="user", entity_id=user.id,
            old_value={"roles": before}, new_value={"roles": after},
        )
        db.commit()
        return after
    except Exception:
        db.rollback()
        raise