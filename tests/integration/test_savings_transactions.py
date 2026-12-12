# File: tests/integration/test_savings_transactions.py (file baru)
import pytest
from decimal import Decimal
from sqlalchemy.sql import func
from app.models.enums import MemberStatus
from app.services import savings_service
from app.core.exceptions import (
    MemberNotActiveError,
    WithdrawalNotAllowedError,
    InsufficientBalanceError,
)
from tests.factories.user_factory import create_user
from tests.factories.member_factory import create_pending_member, create_active_member


@pytest.mark.integration
def test_deposit_rejects_pending_member(db_session):
    member_user = create_user(db_session, username='pending-cannot-deposit')
    member = create_pending_member(db_session, member_user)
    db_session.flush()

    with pytest.raises(MemberNotActiveError):
        savings_service.deposit(db_session, member.id, 'SUKARELA', Decimal('10000'), actor_user_id=member_user.id)


@pytest.mark.integration
def test_deposit_rejects_soft_deleted_member(db_session):
    member_user = create_user(db_session, username='deleted-cannot-deposit')
    member = create_active_member(db_session, member_user)
    member.deleted_at = func.now()
    db_session.flush()

    with pytest.raises(MemberNotActiveError):
        savings_service.deposit(db_session, member.id, 'SUKARELA', Decimal('10000'), actor_user_id=member_user.id)


@pytest.mark.integration
def test_withdraw_wajib_is_blocked_end_to_end(db_session):
    member_user = create_user(db_session, username='wajib-no-withdraw')
    member = create_active_member(db_session, member_user)
    db_session.flush()

    savings_service.deposit(db_session, member.id, 'WAJIB', Decimal('50000'), actor_user_id=member_user.id)

    with pytest.raises(WithdrawalNotAllowedError):
        savings_service.withdraw(db_session, member.id, 'WAJIB', Decimal('10000'), actor_user_id=member_user.id)


@pytest.mark.integration
def test_withdraw_more_than_balance_is_blocked(db_session):
    member_user = create_user(db_session, username='insufficient-balance')
    member = create_active_member(db_session, member_user)
    db_session.flush()

    savings_service.deposit(db_session, member.id, 'SUKARELA', Decimal('20000'), actor_user_id=member_user.id)

    with pytest.raises(InsufficientBalanceError):
        savings_service.withdraw(db_session, member.id, 'SUKARELA', Decimal('50000'), actor_user_id=member_user.id)