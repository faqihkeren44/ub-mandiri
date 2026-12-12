import threading
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
import pytest

from app.core.exceptions import InsufficientBalanceError
from app.models.audit_log import AuditLog
from app.models.savings import SavingsRecord
from app.services import savings_service
from tests.conftest import TestingSessionLocal
from tests.factories.user_factory import create_user
from tests.factories.member_factory import create_active_member


@pytest.mark.integration
@pytest.mark.concurrency
def test_concurrent_withdrawals_do_not_double_spend():
    setup_db = TestingSessionLocal()
    actor_id = None
    member_user_id = None
    member_id = None

    try:
        actor = create_user(setup_db, username="concurrency-actor")
        member_user = create_user(setup_db, username="concurrency-member")
        member = create_active_member(setup_db, member_user)
        setup_db.flush()

        actor_id = actor.id
        member_user_id = member_user.id
        member_id = member.id

        savings_service.deposit(
            setup_db,
            member_id=member_id,
            savings_type="SUKARELA",
            amount=Decimal("100000"),
            actor_user_id=actor_id,
        )
        setup_db.commit()

        barrier = threading.Barrier(2)

        def attempt_withdraw():
            db = TestingSessionLocal()
            try:
                barrier.wait(timeout=10)
                record = savings_service.withdraw(
                    db,
                    member_id=member_id,
                    savings_type="SUKARELA",
                    amount=Decimal("80000"),
                    actor_user_id=actor_id,
                )
                return ("ok", record.id)
            except InsufficientBalanceError as exc:
                return ("insufficient", str(exc))
            except Exception as exc:
                return ("error", str(exc))
            finally:
                db.close()

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(attempt_withdraw) for _ in range(2)]
            results = [f.result(timeout=30) for f in futures]

        successes = [r for r in results if r[0] == "ok"]
        insufficient = [r for r in results if r[0] == "insufficient"]
        unexpected_errors = [r for r in results if r[0] == "error"]

        assert len(unexpected_errors) == 0, f"Error tak terduga: {unexpected_errors}"
        assert len(successes) == 1
        assert len(insufficient) == 1

        fresh = TestingSessionLocal()
        try:
            withdrawal_count = (
                fresh.query(SavingsRecord)
                .filter(
                    SavingsRecord.member_id == member_id,
                    SavingsRecord.transaction_type == "WITHDRAWAL",
                )
                .count()
            )
            assert withdrawal_count == 1
        finally:
            fresh.close()
    finally:
        cleanup_db = TestingSessionLocal()
        try:
            if member_id is not None:
                cleanup_db.query(SavingsRecord).filter(
                    SavingsRecord.member_id == member_id
                ).delete(synchronize_session=False)
            if actor_id is not None:
                cleanup_db.query(AuditLog).filter(
                    AuditLog.user_id == actor_id
                ).delete(synchronize_session=False)
            if member_id is not None:
                cleanup_db.query(SavingsRecord).filter(
                    SavingsRecord.member_id == member_id
                ).delete(synchronize_session=False)
            user_ids = [uid for uid in (actor_id, member_user_id) if uid is not None]
            if member_id is not None:
                from app.models.member import Member
                cleanup_db.query(Member).filter(Member.id == member_id).delete(synchronize_session=False)
            if user_ids:
                from app.models.user import User
                cleanup_db.query(User).filter(User.id.in_(user_ids)).delete(synchronize_session=False)
            cleanup_db.commit()
        finally:
            cleanup_db.close()
            setup_db.close()