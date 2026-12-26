# app/repositories/dkm_group_repository.py
from sqlalchemy.orm import Session
from app.models.dkm_group import DkmGroup

def list_active(db: Session) -> list[DkmGroup]:
    return db.query(DkmGroup).filter(DkmGroup.is_active.is_(True)).order_by(DkmGroup.name).all()

def get_active(db: Session, group_id: int) -> DkmGroup | None:
    return db.query(DkmGroup).filter(DkmGroup.id == group_id, DkmGroup.is_active.is_(True)).first()