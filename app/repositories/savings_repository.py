from decimal import Decimal
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models.savings import SavingsRecord
from app.models.enums import SavingsType, TransactionType

def create(db: Session, record: SavingsRecord) -> SavingsRecord:
    db.add(record)
    db.commit()
    db.refresh(record)
    return record

ZERO = Decimal("0")

def get_balance(db: Session, member_id: int, savings_type: SavingsType) -> Decimal:
    deposits = db.query(func.coalesce(func.sum(SavingsRecord.amount), ZERO)).filter(
        SavingsRecord.member_id == member_id,
        SavingsRecord.savings_type == savings_type,
        SavingsRecord.transaction_type == TransactionType.DEPOSIT,
    ).scalar()
    withdrawals = db.query(func.coalesce(func.sum(SavingsRecord.amount), ZERO)).filter(
        SavingsRecord.member_id == member_id,
        SavingsRecord.savings_type == savings_type,
        SavingsRecord.transaction_type == TransactionType.WITHDRAWAL,
    ).scalar()
    balance = (deposits or ZERO) - (withdrawals or ZERO)
    return balance.quantize(Decimal("1"))

def list_history(db: Session, member_id: int, savings_type: SavingsType | None = None, limit: int = 20, offset: int = 0):
    query = db.query(SavingsRecord).filter(SavingsRecord.member_id == member_id)
    if savings_type is not None:
        query = query.filter(SavingsRecord.savings_type == savings_type)
    return (
        query.order_by(SavingsRecord.created_at.desc(), SavingsRecord.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )