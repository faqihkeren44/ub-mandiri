import pytest
from app.models.member import Member
from tests.factories.user_factory import create_user
from tests.factories.member_factory import create_pending_member

@pytest.mark.integration
def test_soft_delete_keeps_member_row(db_session):
    user = create_user(db_session, username="soft-delete-user")
    member = create_pending_member(db_session, user)
    db_session.flush()

    from app.services.member_service import soft_delete_member

    soft_delete_member(db_session, member.id)
    db_session.flush()

    stored = db_session.query(Member).filter(Member.id == member.id).one()

    assert stored.deleted_at is not None

@pytest.mark.integration
def test_deleted_member_is_excluded_from_list(db_session):
    active_user = create_user(db_session, username="visible-member-user")
    deleted_user = create_user(db_session, username="deleted-member-user")

    visible = create_pending_member(db_session, active_user)
    hidden = create_pending_member(db_session, deleted_user)
    db_session.flush()

    from app.services.member_service import soft_delete_member, list_members

    soft_delete_member(db_session, hidden.id)

    results = list_members(db_session)
    result_ids = {item.id for item in results}

    assert visible.id in result_ids
    assert hidden.id not in result_ids
