from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import require_permission
from app.models.enums import SavingsType, TransactionType
from app.schemas.savings import (
    SavingsRequest,
    BalanceResponse, SavingsHistoryItem,
    SavingsOwnRequest,
    SavingsRequestOut,
    RejectRequestBody
)
from app.services import savings_service, savings_request_service
from app.repositories import member_repository
from app.core.exceptions import MemberNotActiveError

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

@router.get("/history/me", response_model=list[SavingsHistoryItem])
def my_history(
    savings_type: SavingsType | None = None,
    limit: int = 20,
    offset: int = 0,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("savings.view_own")),
):
    member = member_repository.get_by_user_id(db, actor_id)
    if member is None:
        raise MemberNotActiveError("Anggota tidak ditemukan untuk akun ini")
    return savings_service.get_history(db, member.id, savings_type, limit, offset)

@router.get("/history/{member_id}", response_model=list[SavingsHistoryItem])
def member_history(
    member_id: int,
    savings_type: SavingsType | None = None,
    limit: int = 20,
    offset: int = 0,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("savings.view_all")),
):
    return savings_service.get_history(db, member_id, savings_type, limit, offset)

# ---------- Anggota (identitas dari token, tanpa member_id) ----------
@router.post("/deposit/me", response_model=SavingsRequestOut, status_code=202)
def deposit_me(
    data: SavingsOwnRequest,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("savings.deposit_own")),
):
    return savings_request_service.create_own_request(
        db, actor_id, TransactionType.DEPOSIT, data.savings_type, data.amount)


@router.post("/withdraw/me", response_model=SavingsRequestOut, status_code=202)
def withdraw_me(
    data: SavingsOwnRequest,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("savings.withdraw_own")),
):
    return savings_request_service.create_own_request(
        db, actor_id, TransactionType.WITHDRAWAL, data.savings_type, data.amount)


@router.get("/requests/me", response_model=list[SavingsRequestOut])
def my_requests(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("savings.view_own")),
):
    return savings_request_service.list_own_requests(db, actor_id, skip, limit)


# ---------- Petugas ----------
@router.get("/requests/pending", response_model=list[SavingsRequestOut])
def pending_requests(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("savings.view_requests")),
):
    items, _total = savings_request_service.list_pending(db, skip, limit)
    return items


@router.post("/requests/{request_id}/approve", response_model=SavingsRequestOut)
def approve_request(
    request_id: int,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("savings.approve")),
):
    return savings_request_service.approve_request(db, request_id, actor_user_id=actor_id)


@router.post("/requests/{request_id}/reject", response_model=SavingsRequestOut)
def reject_request(
    request_id: int,
    body: RejectRequestBody | None = None,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("savings.reject")),
):
    reason = body.reason if body else None
    return savings_request_service.reject_request(db, request_id, actor_user_id=actor_id, reason=reason)