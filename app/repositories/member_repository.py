from sqlalchemy.orm import Session
from app.models.member import Member

def create(db: Session, member: Member) -> Member:
    db.add(member)
    db.commit()
    db.refresh(member)
    return member

def get_by_identity_number(db: Session, identity_number: str) -> Member | None:
    return db.query(Member).filter(Member.identity_number == identity_number).first()