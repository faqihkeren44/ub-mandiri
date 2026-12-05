import pytest
from sqlalchemy.exc import DBAPIError
from app.models.member import Member
from app.models.enums import MemberStatus
from tests.factories.user_factory import create_user

@pytest.mark.integration
def test_database_rejects_invalid_member_status(db_session):
    # Buat user terlebih dahulu dan isi field wajib Member sesuai model.
    user = create_user(db_session, username="enum-invalid-user")

    member = Member(
        user_id=user.id,
        status="NOT_A_REAL_STATUS",
        # Isi field wajib lain sesuai model aktual.
    )
    db_session.add(member)

    with pytest.raises(DBAPIError):
        db_session.flush()

    db_session.rollback()

@pytest.mark.integration
def test_member_status_enum_accepts_defined_values(db_session):
    assert {item.value for item in MemberStatus} == {
        "PENDING",
        "ACTIVE",
        "REJECTED",
    }