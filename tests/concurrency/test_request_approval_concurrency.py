import threading
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import text

from app.core.database import SessionLocal
from app.models.enums import SavingsType, TransactionType
from app.models.savings import SavingsRecord
from app.repositories import savings_repository
from app.services import savings_request_service, savings_service
from tests.factories.user_factory import create_member_user, create_officer

_USERS = "(SELECT id FROM users WHERE username LIKE :p)"
_CLEANUP = [
    f"DELETE FROM audit_logs WHERE user_id IN {_USERS}",
    f"DELETE FROM savings_requests WHERE requested_by_user_id IN {_USERS}",
    f"DELETE FROM savings_records WHERE member_id IN (SELECT id FROM members WHERE user_id IN {_USERS})",
    f"DELETE FROM user_roles WHERE user_id IN {_USERS}",
    f"DELETE FROM members WHERE user_id IN {_USERS}",
    "DELETE FROM users WHERE username LIKE :p",
    "DELETE FROM role_permissions WHERE role_id IN (SELECT id FROM roles WHERE code LIKE :r)",
    "DELETE FROM roles WHERE code LIKE :r",
]


@pytest.fixture()
def committed_db():
    """Session NYATA (data benar-benar ter-commit, terlihat oleh thread lain).
    Semua data diawali prefix unik, lalu dihapus saat selesai supaya
    test_migrations (yang mengharapkan users/members kosong) tidak rusak."""
    db = SessionLocal()
    prefix = f"cc{uuid4().hex[:8]}"
    try:
        yield db, prefix
    finally:
        db.rollback()
        params = {"p": f"{prefix}%", "r": f"OFFICER_{prefix.upper()}%"}
        for stmt in _CLEANUP:
            db.execute(text(stmt), params)
        db.commit()
        db.close()


def _approve_in_parallel(pairs):
    barrier = threading.Barrier(len(pairs))

    def attempt(request_id, officer_id):
        db = SessionLocal()
        try:
            barrier.wait(timeout=10)
            savings_request_service.approve_request(db, request_id, actor_user_id=officer_id)
            return "ok"
        except Exception as exc:
            return type(exc).__name__
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=len(pairs)) as pool:
        futures = [pool.submit(attempt, r, o) for r, o in pairs]
        return [f.result(timeout=30) for f in futures]


@pytest.mark.integration
@pytest.mark.concurrency
def test_two_officers_approving_same_request_creates_single_record(committed_db):
    db, p = committed_db
    user, member = create_member_user(db, f"{p}-m", f"UB-{p}")
    officer_1 = create_officer(db, f"{p}-o1", "savings.approve")
    officer_2 = create_officer(db, f"{p}-o2", "savings.approve")
    db.commit()
    request = savings_request_service.create_own_request(
        db, user.id, TransactionType.DEPOSIT, SavingsType.SUKARELA, Decimal("100000"))

    results = _approve_in_parallel([(request.id, officer_1.id), (request.id, officer_2.id)])

    assert results.count("ok") == 1
    assert "SavingsRequestAlreadyProcessedError" in results

    fresh = SessionLocal()
    try:
        assert fresh.query(SavingsRecord).filter_by(member_id=member.id).count() == 1
    finally:
        fresh.close()


@pytest.mark.integration
@pytest.mark.concurrency
def test_approving_two_withdrawals_cannot_overdraw_balance(committed_db):
    db, p = committed_db
    user, member = create_member_user(db, f"{p}-m", f"UB-{p}")
    officer_1 = create_officer(db, f"{p}-o1", "savings.approve")
    officer_2 = create_officer(db, f"{p}-o2", "savings.approve")
    db.commit()
    savings_service.deposit(db, member.id, SavingsType.SUKARELA, Decimal("100000"),
                            actor_user_id=officer_1.id)
    req_a = savings_request_service.create_own_request(
        db, user.id, TransactionType.WITHDRAWAL, SavingsType.SUKARELA, Decimal("80000"))
    req_b = savings_request_service.create_own_request(
        db, user.id, TransactionType.WITHDRAWAL, SavingsType.SUKARELA, Decimal("80000"))

    results = _approve_in_parallel([(req_a.id, officer_1.id), (req_b.id, officer_2.id)])

    assert results.count("ok") == 1
    assert "InsufficientBalanceError" in results

    fresh = SessionLocal()
    try:
        balance = savings_repository.get_balance(fresh, member.id, SavingsType.SUKARELA)
        assert balance == Decimal("20000")
    finally:
        fresh.close()