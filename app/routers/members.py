from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import require_permission
from app.schemas.member import MemberCreate, MemberOut
from app.services import member_service

router = APIRouter(prefix="/members", tags=["members"])

@router.post("/register", response_model=MemberOut)
def register(data: MemberCreate, db: Session = Depends(get_db)):
    try:
        return member_service.register_member(db, data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/pending", response_model=list[MemberOut])
def list_pending(db: Session = Depends(get_db), user_id: int = Depends(require_permission("members.view_pending"))):
    return member_service.list_pending_members(db)

@router.post("/{member_id}/approve", response_model=MemberOut)
def approve(member_id: int, db: Session = Depends(get_db), user_id: int = Depends(require_permission("members.approve"))):
    try:
        return member_service.approve_member(db, member_id, actor_user_id=user_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/{member_id}/reject", response_model=MemberOut)
def reject(member_id: int, db: Session = Depends(get_db), user_id: int = Depends(require_permission("members.reject"))):
    try:
        return member_service.reject_member(db, member_id, actor_user_id=user_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))