from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import require_permission
from app.models.enums import SavingsType
from app.schemas.savings import SavingsRequest, BalanceResponse
from app.services import savings_service

router = APIRouter(prefix="/savings", tags=["savings"])

@router.post("/deposit")
def deposit(
    data: SavingsRequest,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission('savings.deposit')),
):
    record = savings_service.deposit(db, data.member_id, data.savings_type, data.amount, actor_user_id=actor_id)
    return {"id": record.id, "status": "recorded"}

@router.post("/withdraw")
def withdraw(
    data: SavingsRequest,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission('savings.withdraw')),
):
    record = savings_service.withdraw(db, data.member_id, data.savings_type, data.amount, actor_user_id=actor_id)
    return {"id": record.id, "status": "recorded"}

@router.get('/balance/me', response_model=BalanceResponse)
def my_balance(
    savings_type: SavingsType,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission('savings.view_own')),
):
    result = savings_service.get_own_balance(db, actor_id, savings_type)
    return BalanceResponse(member_id=result.member_id, savings_type=savings_type, balance=result.balance)

@router.get('/balance/{member_id}', response_model=BalanceResponse)
def member_balance(
    member_id: int,
    savings_type: SavingsType,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission('savings.view_all')),
):
    balance = savings_service.get_member_balance(db, member_id, savings_type)
    return BalanceResponse(member_id=member_id, savings_type=savings_type, balance=balance)