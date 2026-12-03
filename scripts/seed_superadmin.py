import os
import sys
from getpass import getpass

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.user import User
from app.models.role import Role, user_roles


def main() -> None:
    db = SessionLocal()
    try:
        # Bootstrap hanya boleh membuat akun pertama; jangan membuat duplikat.
        existing = db.query(User).filter(User.username == "admin").first()
        if existing:
            raise RuntimeError("Username 'admin' sudah digunakan; bootstrap dibatalkan.")

        role = db.query(Role).filter(Role.code == "SUPERADMIN").first()
        if role is None:
            raise RuntimeError("Role SUPERADMIN tidak ditemukan. Jalankan migration RBAC terlebih dahulu.")

        password = getpass("Password SUPERADMIN: ")
        confirmation = getpass("Ulangi password: ")
        if len(password) < 12:
            raise ValueError("Password minimal 12 karakter.")
        if password != confirmation:
            raise ValueError("Konfirmasi password tidak cocok.")

        user = User(username="admin", hashed_password=hash_password(password))
        db.add(user)
        db.flush()
        db.execute(user_roles.insert().values(user_id=user.id, role_id=role.id))
        db.commit()
        print(f"SUPERADMIN berhasil dibuat dengan user_id: {user.id}")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()