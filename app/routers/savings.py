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
    record = savings_service.deposit(db, data.member_id, data.savings_type, data.amount)
    return {"id": record.id, "status": "recorded"}

@router.post("/withdraw")
def withdraw(
    data: SavingsRequest,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission('savings.withdraw')),
):
    try:
        record = savings_service.withdraw(db, data.member_id, data.savings_type, data.amount)
        return {"id": record.id, "status": "recorded"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
@router.get("/balance", response_model=BalanceResponse)
def get_balance(member_id: int, savings_type: SavingsType, db: Session = Depends(get_db)):
    balance = savings_service.get_balance(db, member_id, savings_type)
    return BalanceResponse(member_id=member_id, savings_type=savings_type, balance=balance)