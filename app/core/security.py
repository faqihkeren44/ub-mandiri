from datetime import datetime, timedelta
from passlib.context import CryptContext
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from jose import jwt, JWTError
from app.core.config import settings

# Hashing password menggunakan bcrypt
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)

def create_access_token(subject: str) -> str:
    expire = datetime.utcnow() + timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode({"sub": subject, "exp": expire}, settings.secret_key, algorithm="HS256")

# OAuth2PasswordBearer token JWT admin
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/admin/login")

def get_current_admin_id(token: str = Depends(oauth2_scheme)) -> int:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        subject = payload.get("sub", "")
    except JWTError:
        raise HTTPException(status_code=401, detail="Token tidak valid")
    if not subject.startswith("admin:"):
        raise HTTPException(status_code=403, detail="Hanya admin yang boleh mengakses endpoint ini")
    return int(subject.split(":")[1])