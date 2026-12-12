# File: scripts/seed_superadmin.py (edit file yang sudah ada agar fungsi inti terpisah dari getpass)
import os
import sys
from getpass import getpass
from sqlalchemy.orm import Session

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.user import User
from app.models.role import Role, user_roles


def create_superadmin(
    db: Session,
    username: str,
    password: str,
    confirmation: str,
) -> User:
    try:
        existing = db.query(User).filter(User.username == username).first()
        if existing:
            raise RuntimeError(f"Username '{username}' sudah digunakan; bootstrap dibatalkan.")

        role = db.query(Role).filter(Role.code == "SUPERADMIN").first()
        if role is None:
            raise RuntimeError("Role SUPERADMIN tidak ditemukan. Jalankan migration RBAC terlebih dahulu.")

        if len(password) < 12:
            raise ValueError("Password minimal 12 karakter.")
        if password != confirmation:
            raise ValueError("Konfirmasi password tidak cocok.")

        user = User(username=username, hashed_password=hash_password(password))
        db.add(user)
        db.flush()
        db.execute(user_roles.insert().values(user_id=user.id, role_id=role.id))
        db.commit()
        db.refresh(user)
        return user
    except Exception:
        db.rollback()
        raise


def main() -> None:
    db = SessionLocal()
    try:
        username = getpass("Username SUPERADMIN: ")
        password = getpass("Password SUPERADMIN: ")
        confirmation = getpass("Ulangi password: ")
        user = create_superadmin(db, username=username, password=password, confirmation=confirmation)
        print(f"SUPERADMIN berhasil dibuat dengan user_id: {user.id}")
    finally:
        db.close()


if __name__ == "__main__":
    main()