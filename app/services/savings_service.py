# app/services/savings_service.py
from sqlalchemy.orm import Session
from app.models.savings import SavingsRecord
from app.repositories import savings_repository

def deposit(db: Session, member_id: int, savings_type: str, amount: float) -> SavingsRecord:
    record = SavingsRecord(
        member_id=member_id, savings_type=savings_type,
        transaction_type="DEPOSIT", amount=amount,
    )
    return savings_repository.create(db, record)

def withdraw(db: Session, member_id: int, savings_type: str, amount: float) -> SavingsRecord:
    if savings_type == "WAJIB":
        raise ValueError("Simpanan wajib tidak bisa ditarik")
    balance = savings_repository.get_balance(db, member_id, savings_type)
    if amount > balance:
        raise ValueError("Saldo tidak mencukupi")
    record = SavingsRecord(
        member_id=member_id, savings_type=savings_type,
        transaction_type="WITHDRAWAL", amount=amount,
    )
    return savings_repository.create(db, record)

def get_balance(db: Session, member_id: int, savings_type: str) -> float:
    return savings_repository.get_balance(db, member_id, savings_type)