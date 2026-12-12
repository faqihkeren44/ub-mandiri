import pytest
from app.models.enums import MemberStatus
from app.models.audit_log import AuditLog
from app.services.member_service import approve_member, reject_member
from tests.factories.user_factory import create_user
from tests.factories.member_factory import create_pending_member
from app.core.exceptions import MemberAlreadyProcessedError, MemberNotFoundError

@pytest.mark.integration
def test_approve_member_changes_status_and_creates_audit_log(db_session):
    actor = create_user(db_session, username="approver")
    member_user = create_user(db_session, username="member-to-approve")
    member = create_pending_member(db_session, member_user)
    db_session.flush()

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

    with pytest.raises(MemberAlreadyProcessedError, match="sudah diproses"):
        approve_member(db_session, member.id, actor_user_id=actor.id)

@pytest.mark.integration
def test_approve_unknown_member_raises_error(db_session):
    actor = create_user(db_session, username="actor-missing-member")

    with pytest.raises(MemberNotFoundError, match="tidak ditemukan"):
        approve_member(db_session, 99999999, actor_user_id=actor.id)