# File: tests/integration/test_savings_audit.py (file baru)
import pytest
from decimal import Decimal
import app.services.savings_service as service
from app.models.savings import SavingsRecord
from app.models.audit_log import AuditLog
from tests.factories.user_factory import create_user
from tests.factories.member_factory import create_active_member


@pytest.mark.integration
def test_deposit_creates_audit_log(db_session):
    actor = create_user(db_session, username='audit-actor-deposit')
    member_user = create_user(db_session, username='audit-member-deposit')
    member = create_active_member(db_session, member_user)
    db_session.flush()

    record = service.deposit(db_session, member.id, 'SUKARELA', Decimal('25000'), actor_user_id=actor.id)

    log = (
        db_session.query(AuditLog)
        .filter(
            AuditLog.action == 'DEPOSIT',
            AuditLog.entity == 'savings_record',
            AuditLog.entity_id == record.id,
        )
        .one()
    )
    assert log.user_id == actor.id
    assert log.new_value['amount'] == '25000'


@pytest.mark.integration
def test_deposit_rolls_back_if_audit_creation_fails(db_session, monkeypatch):
    actor = create_user(db_session, username='audit-fail-actor')
    member_user = create_user(db_session, username='audit-fail-member')
    member = create_active_member(db_session, member_user)
    db_session.commit()

    def fail_audit(*args, **kwargs):
        raise RuntimeError('simulated audit failure')

    monkeypatch.setattr(service.audit_log_repository, 'create', fail_audit)

    with pytest.raises(RuntimeError):
        service.deposit(db_session, member.id, 'SUKARELA', Decimal('25000'), actor_user_id=actor.id)

    db_session.rollback()
    db_session.expire_all()

    count = db_session.query(SavingsRecord).filter(SavingsRecord.member_id == member.id).count()
    assert count == 0