# app/repositories/savings_request_repository.py
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.enums import RequestStatus
from app.models.savings_request import SavingsRequest


def create(db: Session, request: SavingsRequest) -> SavingsRequest:
    db.add(request)
    db.flush()          # TIDAK commit; service yang memegang transaksi
    return request


def get_by_id_for_update(db: Session, request_id: int) -> SavingsRequest | None:
    stmt = select(SavingsRequest).where(SavingsRequest.id == request_id).with_for_update()
    return db.execute(stmt).scalar_one_or_none()


def list_by_status(db: Session, status: RequestStatus, skip: int = 0, limit: int = 20) -> tuple[list[SavingsRequest], int]:
    query = db.query(SavingsRequest).filter(SavingsRequest.status == status)
    total = query.count()
    items = query.order_by(SavingsRequest.created_at.asc(), SavingsRequest.id.asc()).offset(skip).limit(limit).all()
    return items, total


def list_by_member(db: Session, member_id: int, skip: int = 0, limit: int = 20) -> list[SavingsRequest]:
    return (
        db.query(SavingsRequest)
        .filter(SavingsRequest.member_id == member_id)
        .order_by(SavingsRequest.created_at.desc(), SavingsRequest.id.desc())
        .offset(skip).limit(limit).all()
    )