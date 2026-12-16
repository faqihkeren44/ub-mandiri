from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import require_permission, get_current_user_id
from app.schemas.member import MemberCreate, MemberOut, MemberListResponse
from app.services import member_service

router = APIRouter(prefix="/members", tags=["members"])

@router.get("", response_model=MemberListResponse)
def list_members(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    search: str | None = None,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("members.view_all")),
):
    items, total = member_service.list_members(db, skip, limit, search)
    return MemberListResponse(items=items, total=total, skip=skip, limit=limit)

@router.post("/register", response_model=MemberOut)
def register(data: MemberCreate, db: Session = Depends(get_db)):
    return member_service.register_member(db, data)

@router.get("/pending", response_model=list[MemberOut])
def list_pending(db: Session = Depends(get_db), user_id: int = Depends(require_permission("members.view_pending"))):
    return member_service.list_pending_members(db)

@router.get("/me", response_model=MemberOut)
def my_profile(db: Session = Depends(get_db), actor_id: int = Depends(get_current_user_id)):
    return member_service.get_own_profile(db, actor_id)

@router.get("/{member_id}", response_model=MemberOut)
def get_member(
    member_id: int,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("members.view_all")),
):
    return member_service.get_member_profile(db, member_id)

@router.delete("/{member_id}", status_code=204)
def delete_member(
    member_id: int,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("members.delete")),
):
    member_service.soft_delete_member(db, member_id, actor_user_id=actor_id)

@router.post("/{member_id}/approve", response_model=MemberOut)
def approve(member_id: int, db: Session = Depends(get_db), user_id: int = Depends(require_permission("members.approve"))):
    return member_service.approve_member(db, member_id, actor_user_id=user_id)

@router.post("/{member_id}/reject", response_model=MemberOut)
def reject(member_id: int, db: Session = Depends(get_db), user_id: int = Depends(require_permission("members.reject"))):
    try:
        return member_service.reject_member(db, member_id, actor_user_id=user_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))