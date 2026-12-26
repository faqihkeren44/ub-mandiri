from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.schemas.member import DkmGroupOut
from app.services import dkm_group_service

router = APIRouter(prefix="/dkm-groups", tags=["dkm"])

@router.get("", response_model=list[DkmGroupOut])
def list_groups(db: Session = Depends(get_db)):
    return dkm_group_service.list_active(db)