import pytest
from app.models.counter import MemberNumberCounter

@pytest.mark.integration
def test_member_number_counter_increments(db_session):
    from app.services.member_service import generate_member_number

    first = generate_member_number(db_session)
    second = generate_member_number(db_session)

    assert first != second
