import pytest
from app.models.user import User
from app.models.member import Member
from app.models.enums import MemberStatus
from app.models.audit_log import AuditLog

from app.schemas.member import MemberCreate
from app.services.member_service import register_member

from tests.factories.user_factory import create_user
from tests.factories.member_factory import create_pending_member

@pytest.mark.integration
def test_register_member_creates_user_member_and_anggota_role(db_session):
    payload = MemberCreate(
        full_name="Budi Santoso",
        identity_number="3201010101900001",
        password="StrongMemberPassword123!",
    )

    member = register_member(db_session, payload)
    db_session.refresh(member)

    assert member.status == MemberStatus.PENDING
    assert member.member_number is None
    assert member.user_id is not None

    user = db_session.query(User).filter(User.id == member.user_id).one()
    assert user.hashed_password != "StrongMemberPassword123!"

@pytest.mark.integration
def test_approve_member_changes_status_and_creates_audit_log(db_session):
    actor = create_user(db_session, username="approver")
    member_user = create_user(db_session, username="member-to-approve")
    member = create_pending_member(db_session, member_user)
    db_session.flush()

    from app.services.member_service import approve_member

    approved = approve_member(
        db_session,
        member.id,
        actor_user_id=actor.id,
    )

    db_session.refresh(approved)

    assert approved.status == MemberStatus.ACTIVE
    assert approved.member_number is not None

    log = (
        db_session.query(AuditLog)
        .filter(
            AuditLog.user_id == actor.id,
            AuditLog.action == "APPROVE",
            AuditLog.entity == "member",
            AuditLog.entity_id == member.id,
        )
        .one()
    )

    assert log.old_value["status"] == "PENDING"
    assert log.new_value["status"] == "ACTIVE"
    assert log.new_value["member_number"] == approved.member_number

@pytest.mark.integration
def test_reject_member_changes_status_and_creates_audit_log(db_session):
    actor = create_user(db_session, username="rejector")
    member_user = create_user(db_session, username="member-to-reject")
    member = create_pending_member(db_session, member_user)
    db_session.flush()

    from app.services.member_service import reject_member

    rejected = reject_member(
        db_session,
        member.id,
        actor_user_id=actor.id,
    )

    db_session.refresh(rejected)

    assert rejected.status == MemberStatus.REJECTED

    log = (
        db_session.query(AuditLog)
        .filter(
            AuditLog.user_id == actor.id,
            AuditLog.action == "REJECT",
            AuditLog.entity == "member",
            AuditLog.entity_id == member.id,
        )
        .one()
    )

    assert log.old_value["status"] == "PENDING"
    assert log.new_value["status"] == "REJECTED"

@pytest.mark.integration
def test_approve_already_processed_member_is_rejected(db_session):
    actor = create_user(db_session, username="approver-again")
    member_user = create_user(db_session, username="already-active-user")
    member = create_pending_member(
        db_session,
        member_user,
        status=MemberStatus.ACTIVE,
    )
    db_session.flush()

    from app.services.member_service import approve_member

    with pytest.raises(ValueError, match="sudah diproses"):
        approve_member(db_session, member.id, actor_user_id=actor.id)

@pytest.mark.integration
def test_approve_unknown_member_raises_error(db_session):
    actor = create_user(db_session, username="actor-missing-member")

    from app.services.member_service import approve_member

    with pytest.raises(ValueError, match="tidak ditemukan"):
        approve_member(db_session, 99999999, actor_user_id=actor.id)