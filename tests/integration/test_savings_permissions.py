# File: tests/integration/test_savings_permissions.py (file baru)
import pytest
from tests.factories.user_factory import (
    create_user,
    get_or_create_role,
    get_or_create_permission,
    assign_role,
    grant_permission,
    make_auth_headers,
)
from tests.factories.member_factory import create_active_member


def _user_with_permission(db_session, username, perm_code):
    user = create_user(db_session, username=username)
    role = get_or_create_role(db_session, f'ROLE_{perm_code.upper()}')
    permission = get_or_create_permission(db_session, perm_code)
    assign_role(db_session, user, role)
    grant_permission(db_session, role, permission)
    db_session.flush()
    return user


@pytest.mark.integration
@pytest.mark.api
def test_deposit_requires_permission(client, db_session):
    actor = create_user(db_session, username='no-perm-user')
    member_user = create_user(db_session, username='target-member-deposit')
    member = create_active_member(db_session, member_user)
    db_session.flush()

    response = client.post(
        '/savings/deposit',
        json={'member_id': member.id, 'savings_type': 'SUKARELA', 'amount': '50000'},
        headers=make_auth_headers(actor),
    )

    assert response.status_code == 403


@pytest.mark.integration
@pytest.mark.api
def test_deposit_succeeds_with_permission(client, db_session):
    actor = _user_with_permission(db_session, 'depositor', 'savings.deposit')
    member_user = create_user(db_session, username='target-member-deposit-ok')
    member = create_active_member(db_session, member_user)
    db_session.flush()

    response = client.post(
        '/savings/deposit',
        json={'member_id': member.id, 'savings_type': 'SUKARELA', 'amount': '50000'},
        headers=make_auth_headers(actor),
    )

    assert response.status_code == 200
    assert response.json()['status'] == 'recorded'


@pytest.mark.integration
@pytest.mark.api
def test_deposit_permission_does_not_grant_withdraw(client, db_session):
    actor = _user_with_permission(db_session, 'deposit-only', 'savings.deposit')
    member_user = create_user(db_session, username='target-member-no-withdraw')
    member = create_active_member(db_session, member_user)
    db_session.flush()

    response = client.post(
        '/savings/withdraw',
        json={'member_id': member.id, 'savings_type': 'SUKARELA', 'amount': '10000'},
        headers=make_auth_headers(actor),
    )

    assert response.status_code == 403