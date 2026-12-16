from decimal import Decimal
from dataclasses import dataclass
from sqlalchemy.orm import Session
from app.models.savings import SavingsRecord
from app.models.enums import SavingsType, TransactionType, MemberStatus
from app.repositories import member_repository, savings_repository, audit_log_repository
from app.core.exceptions import (
    MemberNotActiveError,
    WithdrawalNotAllowedError,
    InsufficientBalanceError,
)

def deposit(db, member_id: int, savings_type: SavingsType, amount: Decimal, actor_user_id: int) -> SavingsRecord:
    savings_type = SavingsType(savings_type)
    member = member_repository.get_active_member(db, member_id)
    if member is None:
        raise MemberNotActiveError('Anggota tidak aktif atau tidak ditemukan')

    try:
        record = SavingsRecord(
            member_id=member.id, savings_type=savings_type,
            transaction_type=TransactionType.DEPOSIT, amount=amount,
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

def withdraw(db, member_id: int, savings_type: SavingsType, amount: Decimal, actor_user_id: int) -> SavingsRecord:
    savings_type = SavingsType(savings_type)
    try:
        member = member_repository.get_by_id_for_update(db, member_id)
        if member is None or member.status != MemberStatus.ACTIVE or member.deleted_at is not None:
            raise MemberNotActiveError('Anggota tidak aktif atau tidak ditemukan')

        if savings_type == SavingsType.WAJIB:
            raise WithdrawalNotAllowedError('Simpanan wajib tidak bisa ditarik')

        balance = savings_repository.get_balance(db, member.id, savings_type)
        if amount > balance:
            raise InsufficientBalanceError('Saldo tidak mencukupi')

        record = SavingsRecord(
            member_id=member.id, savings_type=savings_type,
            transaction_type=TransactionType.WITHDRAWAL, amount=amount,
        )
        db.add(record)
        db.flush()

        audit_log_repository.create(
            db, user_id=actor_user_id, action='WITHDRAWAL',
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

def get_balance(db: Session, member_id: int, savings_type: SavingsType) -> float:
    return savings_repository.get_balance(db, member_id, savings_type)

@dataclass
class OwnBalanceResult:
    member_id: int
    balance: Decimal

def get_own_balance(db, actor_user_id: int, savings_type: SavingsType) -> OwnBalanceResult:
    member = member_repository.get_by_user_id(db, actor_user_id)
    if member is None:
        raise MemberNotActiveError('Anggota tidak ditemukan untuk akun ini')
    balance = savings_repository.get_balance(db, member.id, savings_type)
    return OwnBalanceResult(member_id=member.id, balance=balance)

def get_member_balance(db, member_id: int, savings_type: SavingsType) -> Decimal:
    return savings_repository.get_balance(db, member_id, savings_type)

def get_history(db, member_id: int, savings_type: SavingsType | None, limit: int, offset: int):
    return savings_repository.list_history(db, member_id, savings_type, limit, offset)

def _audit_payload(member_id: int, savings_type: SavingsType, amount: Decimal, request_id: int | None) -> dict:
    payload = {"member_id": member_id, "savings_type": savings_type.value, "amount": str(amount)}
    if request_id is not None:
        payload["request_id"] = request_id   # jejak: transaksi ini berasal dari pengajuan mana
    return payload

def apply_deposit(db, member_id: int, savings_type: SavingsType, amount: Decimal,
                  actor_user_id: int, request_id: int | None = None) -> SavingsRecord:
    """Inti setoran. TIDAK commit — pemanggil wajib commit/rollback."""
    savings_type = SavingsType(savings_type)
    member = member_repository.get_active_member(db, member_id)
    if member is None:
        raise MemberNotActiveError("Anggota tidak aktif atau tidak ditemukan")

    record = SavingsRecord(member_id=member.id, savings_type=savings_type,
                           transaction_type=TransactionType.DEPOSIT, amount=amount)
    db.add(record)
    db.flush()
    audit_log_repository.create(
        db, user_id=actor_user_id, action="DEPOSIT", entity="savings_record", entity_id=record.id,
        new_value=_audit_payload(member.id, savings_type, amount, request_id),
    )
    return record

def apply_withdrawal(db, member_id: int, savings_type: SavingsType, amount: Decimal,
                     actor_user_id: int, request_id: int | None = None) -> SavingsRecord:
    """Inti penarikan (lock Member -> validasi -> insert). TIDAK commit."""
    savings_type = SavingsType(savings_type)
    member = member_repository.get_by_id_for_update(db, member_id)
    if member is None or member.status != MemberStatus.ACTIVE or member.deleted_at is not None:
        raise MemberNotActiveError("Anggota tidak aktif atau tidak ditemukan")
    if savings_type == SavingsType.WAJIB:
        raise WithdrawalNotAllowedError("Simpanan wajib tidak bisa ditarik")

    balance = savings_repository.get_balance(db, member.id, savings_type)
    if amount > balance:
        raise InsufficientBalanceError("Saldo tidak mencukupi")

    record = SavingsRecord(member_id=member.id, savings_type=savings_type,
                           transaction_type=TransactionType.WITHDRAWAL, amount=amount)
    db.add(record)
    db.flush()
    audit_log_repository.create(
        db, user_id=actor_user_id, action="WITHDRAWAL", entity="savings_record", entity_id=record.id,
        new_value=_audit_payload(member.id, savings_type, amount, request_id),
    )
    return record

def deposit(db, member_id: int, savings_type: SavingsType, amount: Decimal, actor_user_id: int) -> SavingsRecord:
    try:
        record = apply_deposit(db, member_id, savings_type, amount, actor_user_id)
        db.commit()
        db.refresh(record)
        return record
    except Exception:
        db.rollback()
        raise

def withdraw(db, member_id: int, savings_type: SavingsType, amount: Decimal, actor_user_id: int) -> SavingsRecord:
    try:
        record = apply_withdrawal(db, member_id, savings_type, amount, actor_user_id)
        db.commit()
        db.refresh(record)
        return record
    except Exception:
        db.rollback()
        raise