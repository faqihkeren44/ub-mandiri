from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.schemas.member import MemberCreate, MemberOut
from app.services import member_service

router = APIRouter(prefix="/members", tags=["members"])

@router.post("/register", response_model=MemberOut)
def register(data: MemberCreate, db: Session = Depends(get_db)):
    try:
        return member_service.register_member(db, data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))