from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.member import Member
from app.models.enums import MemberStatus

def create(db: Session, member: Member) -> Member:
    db.add(member)
    db.flush()
    return member

def get_by_identity_number(db: Session, identity_number: str) -> Member | None:
    return (
        db.query(Member)
        .filter(Member.identity_number == identity_number, Member.deleted_at.is_(None))
        .first()
    )

def list_by_status(db: Session, status: MemberStatus) -> list[Member]:
    return (
        db.query(Member)
        .filter(Member.status == status, Member.deleted_at.is_(None))
        .all()
    )

def get_by_id(db: Session, member_id: int) -> Member | None:
    return db.query(Member).filter(Member.id == member_id).first()

def list_all(db: Session) -> list[Member]:
    return db.query(Member).filter(Member.deleted_at.is_(None)).all()

def get_active_member(db: Session, member_id: int) -> Member | None:
    return (
        db.query(Member)
        .filter(
            Member.id == member_id,
            Member.status == MemberStatus.ACTIVE,
            Member.deleted_at.is_(None),
        )
        .first()
    )

def get_by_id_for_update(db: Session, member_id: int) -> Member | None:
    stmt = select(Member).where(Member.id == member_id).with_for_update()
    return db.execute(stmt).scalar_one_or_none()

def get_by_user_id(db: Session, user_id: int) -> Member | None:
    return (
        db.query(Member)
        .filter(Member.user_id == user_id, Member.deleted_at.is_(None))
        .first()
    )

def list_members(
    db: Session, skip: int = 0, limit: int = 20, search: str | None = None
) -> tuple[list[Member], int]:
    query = db.query(Member).filter(Member.deleted_at.is_(None))
    if search:
        pattern = f"%{search}%"
        query = query.filter(
            (Member.full_name.ilike(pattern)) | (Member.member_number.ilike(pattern))
        )
    total = query.count()
    items = query.order_by(Member.created_at.desc()).offset(skip).limit(limit).all()
    return items, total