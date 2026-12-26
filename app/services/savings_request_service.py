# app/services/savings_request_service.py
from datetime import datetime, timezone
from decimal import Decimal
from app.core.exceptions import (
    MemberNotActiveError, WithdrawalNotAllowedError, InsufficientBalanceError,
    SavingsRequestNotFoundError, SavingsRequestAlreadyProcessedError, SelfApprovalNotAllowedError,
)
from app.models.enums import NON_WITHDRAWABLE, MemberStatus, RequestStatus, SavingsType, TransactionType
from app.models.savings_request import SavingsRequest
from app.repositories import (
    member_repository, savings_repository, savings_request_repository, audit_log_repository,
)
from app.services import savings_service


def create_own_request(db, actor_user_id: int, transaction_type: TransactionType,
                       savings_type: SavingsType, amount: Decimal) -> SavingsRequest:
    savings_type = SavingsType(savings_type)
    try:
        # member_id SELALU berasal dari token, tidak pernah dari body
        member = member_repository.get_by_user_id(db, actor_user_id)
        if member is None or member.status != MemberStatus.ACTIVE:
            raise MemberNotActiveError("Keanggotaan Anda belum aktif atau tidak ditemukan")

        if transaction_type == TransactionType.WITHDRAWAL:
            # Fail-fast demi pengalaman pengguna. BUKAN pengecekan yang sah:
            # pengecekan sah (dengan row lock) terjadi saat petugas menyetujui.
            if savings_type in NON_WITHDRAWABLE:
                raise WithdrawalNotAllowedError(f"Simpanan {savings_type.value.lower()} tidak bisa ditarik")
            if amount > savings_repository.get_balance(db, member.id, savings_type):
                raise InsufficientBalanceError("Saldo tidak mencukupi")

        request = savings_request_repository.create(db, SavingsRequest(
            member_id=member.id, savings_type=savings_type, transaction_type=transaction_type,
            amount=amount, status=RequestStatus.PENDING, requested_by_user_id=actor_user_id,
        ))
        audit_log_repository.create(
            db, user_id=actor_user_id, action=f"REQUEST_{transaction_type.value}",
            entity="savings_request", entity_id=request.id,
            new_value={"member_id": member.id, "savings_type": savings_type.value,
                       "amount": str(amount), "status": RequestStatus.PENDING.value},
        )
        db.commit()
        db.refresh(request)
        return request
    except Exception:
        db.rollback()
        raise


def approve_request(db, request_id: int, actor_user_id: int) -> SavingsRequest:
    try:
        # Urutan lock SELALU: savings_requests -> members. Jangan dibalik di tempat lain (cegah deadlock).
        request = savings_request_repository.get_by_id_for_update(db, request_id)
        if request is None:
            raise SavingsRequestNotFoundError("Pengajuan tidak ditemukan")
        if request.status != RequestStatus.PENDING:
            raise SavingsRequestAlreadyProcessedError("Pengajuan ini sudah diproses sebelumnya")
        if request.requested_by_user_id == actor_user_id:
            raise SelfApprovalNotAllowedError("Anda tidak boleh menyetujui pengajuan Anda sendiri")

        # Memakai ulang SELURUH aturan Fase 3 (status ACTIVE, WAJIB, saldo, row lock Member, audit transaksi)
        if request.transaction_type == TransactionType.DEPOSIT:
            record = savings_service.apply_deposit(
                db, request.member_id, request.savings_type, request.amount,
                actor_user_id, request_id=request.id)
        else:
            record = savings_service.apply_withdrawal(
                db, request.member_id, request.savings_type, request.amount,
                actor_user_id, request_id=request.id)

        request.status = RequestStatus.APPROVED
        request.processed_by_user_id = actor_user_id
        request.processed_at = datetime.now(timezone.utc)
        request.savings_record_id = record.id
        db.flush()

        audit_log_repository.create(
            db, user_id=actor_user_id, action="APPROVE_REQUEST",
            entity="savings_request", entity_id=request.id,
            old_value={"status": RequestStatus.PENDING.value},
            new_value={"status": RequestStatus.APPROVED.value, "savings_record_id": record.id},
        )
        db.commit()
        db.refresh(request)
        return request
    except Exception:
        db.rollback()
        raise


def reject_request(db, request_id: int, actor_user_id: int, reason: str | None = None) -> SavingsRequest:
    try:
        request = savings_request_repository.get_by_id_for_update(db, request_id)
        if request is None:
            raise SavingsRequestNotFoundError("Pengajuan tidak ditemukan")
        if request.status != RequestStatus.PENDING:
            raise SavingsRequestAlreadyProcessedError("Pengajuan ini sudah diproses sebelumnya")

        request.status = RequestStatus.REJECTED
        request.processed_by_user_id = actor_user_id
        request.processed_at = datetime.now(timezone.utc)
        request.reject_reason = reason
        db.flush()

        audit_log_repository.create(
            db, user_id=actor_user_id, action="REJECT_REQUEST",
            entity="savings_request", entity_id=request.id,
            old_value={"status": RequestStatus.PENDING.value},
            new_value={"status": RequestStatus.REJECTED.value, "reason": reason},
        )
        db.commit()
        db.refresh(request)
        return request
    except Exception:
        db.rollback()
        raise


def list_pending(db, skip: int, limit: int):
    return savings_request_repository.list_by_status(db, RequestStatus.PENDING, skip, limit)


def list_own_requests(db, actor_user_id: int, skip: int, limit: int):
    member = member_repository.get_by_user_id(db, actor_user_id)
    if member is None:
        raise MemberNotActiveError("Anggota tidak ditemukan untuk akun ini")
    return savings_request_repository.list_by_member(db, member.id, skip, limit)