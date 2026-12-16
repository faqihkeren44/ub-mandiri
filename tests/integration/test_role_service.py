# File: tests/integration/test_role_service.py (file baru)
import pytest
from app.core.exceptions import (
    RoleAlreadyAssignedError, RoleNotAssignedError, RoleNotFoundError,
    UserNotFoundError, LastSuperadminError,
)
from app.models.audit_log import AuditLog
from app.services import role_service
from tests.factories.user_factory import create_user


@pytest.mark.integration
def test_assign_role_adds_role_and_writes_audit(db_session):
    actor = create_user(db_session, username="role-actor")
    target = create_user(db_session, username="role-target")

    roles = role_service.assign_role(db_session, "role-target", "BENDAHARA", actor_user_id=actor.id)

    assert roles == ["BENDAHARA"]
    log = db_session.query(AuditLog).filter(
        AuditLog.action == "ASSIGN_ROLE", AuditLog.entity == "user", AuditLog.entity_id == target.id).one()
    assert log.user_id == actor.id
    assert log.old_value == {"roles": []}
    assert log.new_value == {"roles": ["BENDAHARA"]}


@pytest.mark.integration
def test_assign_same_role_twice_is_rejected(db_session):
    actor = create_user(db_session, username="role-actor-dup")
    create_user(db_session, username="role-target-dup")
    role_service.assign_role(db_session, "role-target-dup", "SEKRETARIS", actor_user_id=actor.id)

    with pytest.raises(RoleAlreadyAssignedError):
        role_service.assign_role(db_session, "role-target-dup", "SEKRETARIS", actor_user_id=actor.id)


@pytest.mark.integration
def test_assign_unknown_user_or_role_is_rejected(db_session):
    actor = create_user(db_session, username="role-actor-unk")
    create_user(db_session, username="role-target-unk")

    db_session.commit()
    
    with pytest.raises(UserNotFoundError):
        role_service.assign_role(db_session, "tidak-ada", "BENDAHARA", actor_user_id=actor.id)
    with pytest.raises(RoleNotFoundError):
        role_service.assign_role(db_session, "role-target-unk", "ROLE_NGAWUR", actor_user_id=actor.id)


@pytest.mark.integration
def test_revoke_role_removes_role_and_writes_audit(db_session):
    actor = create_user(db_session, username="role-actor-rev")
    target = create_user(db_session, username="role-target-rev")
    role_service.assign_role(db_session, "role-target-rev", "PENGAWAS", actor_user_id=actor.id)

    roles = role_service.revoke_role(db_session, "role-target-rev", "PENGAWAS", actor_user_id=actor.id)

    assert roles == []
    log = db_session.query(AuditLog).filter(
        AuditLog.action == "REVOKE_ROLE", AuditLog.entity_id == target.id).one()
    assert log.old_value == {"roles": ["PENGAWAS"]}
    assert log.new_value == {"roles": []}


@pytest.mark.integration
def test_revoke_role_not_held_is_rejected(db_session):
    actor = create_user(db_session, username="role-actor-nh")
    create_user(db_session, username="role-target-nh")

    with pytest.raises(RoleNotAssignedError):
        role_service.revoke_role(db_session, "role-target-nh", "BENDAHARA", actor_user_id=actor.id)


@pytest.mark.integration
def test_cannot_revoke_last_superadmin(db_session):
    actor = create_user(db_session, username="role-actor-last")
    sole = create_user(db_session, username="role-sole-superadmin")
    role_service.assign_role(db_session, "role-sole-superadmin", "SUPERADMIN", actor_user_id=actor.id)

    with pytest.raises(LastSuperadminError):
        role_service.revoke_role(db_session, "role-sole-superadmin", "SUPERADMIN", actor_user_id=actor.id)

    assert role_service.list_user_roles(db_session, "role-sole-superadmin") == ["SUPERADMIN"]


@pytest.mark.integration
def test_can_revoke_superadmin_when_another_exists(db_session):
    actor = create_user(db_session, username="role-actor-two")
    create_user(db_session, username="role-sa-1")
    create_user(db_session, username="role-sa-2")
    role_service.assign_role(db_session, "role-sa-1", "SUPERADMIN", actor_user_id=actor.id)
    role_service.assign_role(db_session, "role-sa-2", "SUPERADMIN", actor_user_id=actor.id)

    roles = role_service.revoke_role(db_session, "role-sa-1", "SUPERADMIN", actor_user_id=actor.id)

    assert roles == []