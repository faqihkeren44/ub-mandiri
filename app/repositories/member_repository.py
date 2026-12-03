from sqlalchemy.orm import Session
from app.models.member import Member

def create(db: Session, member: Member) -> Member:
    db.add(member)
    db.commit()
    db.refresh(member)
    return member

def get_by_identity_number(db: Session, identity_number: str) -> Member | None:
    return db.query(Member).filter(Member.identity_number == identity_number).first()

def list_by_status(db: Session, status: str) -> list[Member]:
    return db.query(Member).filter(Member.status == status).all()

def get_by_id(db: Session, member_id: int) -> Member | None:
    return db.query(Member).filter(Member.id == member_id).first()

def list_all(db: Session) -> list[Member]:
    return db.query(Member).filter(Member.deleted_at.is_(None)).all()