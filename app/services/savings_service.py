from decimal import Decimal
from sqlalchemy.orm import Session
from app.core.exceptions import MemberNotActiveError
from app.models.savings import SavingsRecord
from app.models.enums import SavingsType, TransactionType
from app.repositories import member_repository, savings_repository, audit_log_repository

def deposit(db, member_id: int, savings_type: SavingsType, amount: Decimal, actor_user_id: int) -> SavingsRecord:
    member = member_repository.get_active_member(db, member_id)
    if member is None:
        raise MemberNotActiveError('Anggota tidak aktif atau tidak ditemukan')

    try:
        record = SavingsRecord(
            member_id=member.id,
            savings_type=savings_type,
            transaction_type=TransactionType.DEPOSIT, 
            amount=amount,
        )
        db.add(record)
        db.flush()

        audit_log_repository.create(
            db, user_id=actor_user_id, action='DEPOSIT',
            entity='savings_record', entity_id=record.id,
            new_value={
                'member_id': member.id,
                'savings_type': savings_type.value,
                'amount': str(amount),
            },
        )
        db.commit()
        db.refresh(record)
        return record
    except Exception:
        db.rollback()
        raise

def withdraw(db: Session, member_id: int, savings_type: SavingsType, amount: float) -> SavingsRecord:
    if savings_type == SavingsType.WAJIB:
        raise ValueError("Simpanan wajib tidak bisa ditarik")
    balance = savings_repository.get_balance(db, member_id, savings_type)
    if amount > balance:
        raise ValueError("Saldo tidak mencukupi")
    record = SavingsRecord(
        member_id=member_id, savings_type=savings_type,
        transaction_type=TransactionType.WITHDRAWAL, amount=amount,
    )
    return savings_repository.create(db, record)

def get_balance(db: Session, member_id: int, savings_type: SavingsType) -> float:
    return savings_repository.get_balance(db, member_id, savings_type)