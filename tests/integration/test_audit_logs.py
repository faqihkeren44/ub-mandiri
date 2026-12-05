@pytest.mark.integration
def test_approve_unknown_member_raises_error(db_session):
    actor = create_user(db_session, username="actor-missing-member")

    from app.services.member_service import approve_member

    with pytest.raises(ValueError, match="tidak ditemukan"):
        approve_member(db_session, 99999999, actor_user_id=actor.id)
