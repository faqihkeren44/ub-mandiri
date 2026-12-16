import threading
from concurrent.futures import ThreadPoolExecutor
import pytest
from app.core.database import SessionLocal
from app.models.savings import SavingsRecord
from app.models.enums import TransactionType
from app.services import savings_request_service
from tests.factories.user_factory import create_member_user, create_officer


@pytest.mark.integration
@pytest.mark.concurrency
def test_concurrent_approval_of_same_request_creates_single_record(db_session):
    user, member = create_member_user(db_session, "conc-req-member", "UB2026-190")
    officer_1 = create_officer(db_session, "conc-officer-1", "savings.approve")
    officer_2 = create_officer(db_session, "conc-officer-2", "savings.approve")
    request = savings_request_service.create_own_request(
        db_session, user.id, TransactionType.DEPOSIT, "SUKARELA", __import__("decimal").Decimal("100000"))
    db_session.commit()

    barrier = threading.Barrier(2)

    def attempt(officer_id):
        db = SessionLocal()
        try:
            barrier.wait(timeout=10)
            savings_request_service.approve_request(db, request.id, actor_user_id=officer_id)
            return "ok"
        except Exception as exc:
            return f"error:{type(exc).__name__}"
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [f.result(timeout=30) for f in [pool.submit(attempt, o.id) for o in (officer_1, officer_2)]]

    assert results.count("ok") == 1
    assert "error:SavingsRequestAlreadyProcessedError" in results

    fresh = SessionLocal()
    try:
        assert fresh.query(SavingsRecord).filter_by(member_id=member.id).count() == 1
    finally:
        fresh.close()