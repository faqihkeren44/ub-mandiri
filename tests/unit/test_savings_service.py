# File: tests/unit/test_savings_service.py (file baru)
from decimal import Decimal
from unittest.mock import MagicMock
import pytest

import app.services.savings_service as service
from app.core.exceptions import (
    MemberNotActiveError,
    WithdrawalNotAllowedError,
    InsufficientBalanceError,
)
from app.models.enums import SavingsType, MemberStatus


@pytest.mark.unit
def test_deposit_rejects_inactive_member(monkeypatch):
    monkeypatch.setattr(service.member_repository, 'get_active_member', lambda db, member_id: None)

    with pytest.raises(MemberNotActiveError):
        service.deposit(MagicMock(), member_id=1, savings_type=SavingsType.SUKARELA, amount=Decimal('10000'), actor_user_id=99)


@pytest.mark.unit
def test_withdraw_rejects_wajib(monkeypatch):
    fake_member = MagicMock(id=1, status=MemberStatus.ACTIVE, deleted_at=None)
    monkeypatch.setattr(service.member_repository, 'get_by_id_for_update', lambda db, member_id: fake_member)

    with pytest.raises(WithdrawalNotAllowedError):
        service.withdraw(MagicMock(), member_id=1, savings_type=SavingsType.WAJIB, amount=Decimal('10000'), actor_user_id=99)


@pytest.mark.unit
def test_withdraw_rejects_insufficient_balance(monkeypatch):
    fake_member = MagicMock(id=1, status=MemberStatus.ACTIVE, deleted_at=None)
    monkeypatch.setattr(service.member_repository, 'get_by_id_for_update', lambda db, member_id: fake_member)
    monkeypatch.setattr(service.savings_repository, 'get_balance', lambda db, member_id, savings_type: Decimal('5000'))

    with pytest.raises(InsufficientBalanceError):
        service.withdraw(MagicMock(), member_id=1, savings_type=SavingsType.SUKARELA, amount=Decimal('10000'), actor_user_id=99)