# app/routers/auth.py — sekarang benar-benar tipis
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import verify_password, create_access_token
from app.repositories import member_repository
from app.schemas.auth import LoginRequest, LoginResponse

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/login", response_model=LoginResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    member = member_repository.get_by_identity_number(db, data.identity_number)
    if not member or not verify_password(data.password, member.hashed_password):
        raise HTTPException(status_code=401, detail="Nomor identitas atau password salah")
    token = create_access_token(subject=str(member.id))
    return LoginResponse(access_token=token)