import pytest
from app.models.member import Member
from app.models.enums import MemberStatus
from tests.factories.user_factory import create_user
from tests.factories.member_factory import create_pending_member

@pytest.mark.integration
def test_approval_rolls_back_if_audit_creation_fails(
    db_session, monkeypatch
):
    actor = create_user(db_session, username="actor-audit-failure")
    member_user = create_user(db_session, username="member-audit-failure")
    member = create_pending_member(db_session, member_user)
    db_session.commit()

    import app.services.member_service as service

    def fail_audit(*args, **kwargs):
        raise RuntimeError("simulated audit failure")

    monkeypatch.setattr(
        service.audit_log_repository,
        "create",
        fail_audit,
    )

    with pytest.raises(RuntimeError):
        service.approve_member(
            db_session,
            member.id,
            actor_user_id=actor.id,
        )

    db_session.rollback()
    db_session.expire_all()

    persisted = db_session.query(Member).filter(Member.id == member.id).one()
    assert persisted.status == MemberStatus.PENDING