from sqlalchemy.orm import Session
from app.core.security import verify_password
from app.models.admin import Admin
from app.repositories import admin_repository

def authenticate_admin(db: Session, username: str, password: str) -> Admin:
    admin = admin_repository.get_by_username(db, username)
    if not admin or not verify_password(password, admin.hashed_password):
        raise ValueError("Username atau password salah")
    return admin