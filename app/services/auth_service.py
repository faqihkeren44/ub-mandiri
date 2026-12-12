from sqlalchemy.orm import Session
from app.core.security import verify_password
from app.models.user import User
from app.repositories import user_repository
from app.core.exceptions import InvalidCredentialsError

def authenticate_user(db: Session, username: str, password: str) -> User:
    user = user_repository.get_by_username(db, username)
    if not user or not verify_password(password, user.hashed_password):
        raise InvalidCredentialsError("Username atau password salah")
    return user