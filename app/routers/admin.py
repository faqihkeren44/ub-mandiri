from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import create_access_token, get_current_admin_id
from app.schemas.auth import AdminLoginRequest, LoginResponse
from app.schemas.member import MemberOut
from app.services import admin_service, member_service

router = APIRouter(prefix="/admin", tags=["admin"])

@router.post("/login", response_model=LoginResponse)
def login(data: AdminLoginRequest, db: Session = Depends(get_db)):
    try:
        admin = admin_service.authenticate_admin(db, data.username, data.password)
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))
    token = create_access_token(subject=f"admin:{admin.id}")
    return LoginResponse(access_token=token)

@router.get("/members/pending", response_model=list[MemberOut])
def list_pending(db: Session = Depends(get_db), admin_id: int = Depends(get_current_admin_id)):
    return member_service.list_pending_members(db)

@router.post("/members/{member_id}/approve", response_model=MemberOut)
def approve(member_id: int, db: Session = Depends(get_db), admin_id: int = Depends(get_current_admin_id)):
    try:
        return member_service.approve_member(db, member_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/members/{member_id}/reject", response_model=MemberOut)
def reject(member_id: int, db: Session = Depends(get_db), admin_id: int = Depends(get_current_admin_id)):
    try:
        return member_service.reject_member(db, member_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))