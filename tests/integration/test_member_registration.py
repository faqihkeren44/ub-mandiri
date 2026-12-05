import pytest
from app.models.user import User
from app.models.enums import MemberStatus
from app.schemas.member import MemberCreate
from app.services.member_service import register_member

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
