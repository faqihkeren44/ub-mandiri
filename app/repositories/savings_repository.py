from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models.savings import SavingsRecord

def create(db: Session, record: SavingsRecord) -> SavingsRecord:
    db.add(record)
    db.commit()
    db.refresh(record)
    return record

def get_balance(db: Session, member_id: int, savings_type: str) -> float:
    deposits = db.query(func.coalesce(func.sum(SavingsRecord.amount), 0)).filter(
        SavingsRecord.member_id == member_id,
        SavingsRecord.savings_type == savings_type,
        SavingsRecord.transaction_type == "DEPOSIT",
    ).scalar()
    withdrawals = db.query(func.coalesce(func.sum(SavingsRecord.amount), 0)).filter(
        SavingsRecord.member_id == member_id,
        SavingsRecord.savings_type == savings_type,
        SavingsRecord.transaction_type == "WITHDRAWAL",
    ).scalar()
    return float(deposits - withdrawals)