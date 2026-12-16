# app/repositories/role_repository.py
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.models.role import Role, user_roles


def get_by_code(db: Session, code: str) -> Role | None:
    return db.query(Role).filter(Role.code == code).first()


def list_codes_for_user(db: Session, user_id: int) -> list[str]:
    rows = (
        db.query(Role.code)
        .join(user_roles, user_roles.c.role_id == Role.id)
        .filter(user_roles.c.user_id == user_id)
        .order_by(Role.code)
        .all()
    )
    return [row[0] for row in rows]


def user_has_role(db: Session, user_id: int, role_id: int) -> bool:
    stmt = select(func.count()).select_from(user_roles).where(
        user_roles.c.user_id == user_id, user_roles.c.role_id == role_id)
    return db.execute(stmt).scalar_one() > 0


def add_user_role(db: Session, user_id: int, role_id: int) -> None:
    db.execute(user_roles.insert().values(user_id=user_id, role_id=role_id))   # tanpa commit


def remove_user_role(db: Session, user_id: int, role_id: int) -> None:
    db.execute(user_roles.delete().where(
        user_roles.c.user_id == user_id, user_roles.c.role_id == role_id))     # tanpa commit


def count_users_with_role(db: Session, role_id: int) -> int:
    stmt = select(func.count()).select_from(user_roles).where(user_roles.c.role_id == role_id)
    return db.execute(stmt).scalar_one()