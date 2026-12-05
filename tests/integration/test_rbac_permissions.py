import pytest
from tests.factories.user_factory import (
    create_user,
    get_or_create_role,
    get_or_create_permission,
    assign_role,
    grant_permission,
    make_auth_headers,
)

@pytest.mark.integration
@pytest.mark.api
def test_user_with_permission_can_view_pending(client, db_session):
    user = create_user(db_session, username="reviewer")
    role = get_or_create_role(db_session, "REVIEWER")
    permission = get_or_create_permission(db_session, "members.view_pending")

    assign_role(db_session, user, role)
    grant_permission(db_session, role, permission)
    db_session.flush()

    response = client.get(
        "/members/pending",
        headers=make_auth_headers(user),
    )

    assert response.status_code == 200

@pytest.mark.integration
@pytest.mark.api
def test_user_without_permission_gets_403(client, db_session):
    user = create_user(db_session, username="ordinary-user")
    role = get_or_create_role(db_session, "NO_PENDING_ACCESS")
    assign_role(db_session, user, role)
    db_session.flush()

    response = client.get(
        "/members/pending",
        headers=make_auth_headers(user),
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Tidak punya izin untuk aksi ini"

@pytest.mark.api
def test_invalid_token_gets_401(client):
    response = client.get(
        "/members/pending",
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401

@pytest.mark.api
def test_missing_token_is_rejected(client):
    response = client.get("/members/pending")
    assert response.status_code in (401, 403)

@pytest.mark.integration
def test_approve_permission_does_not_grant_reject_permission(
    client, db_session
):
    user = create_user(db_session, username="approver-only")
    role = get_or_create_role(db_session, "APPROVER_ONLY")
    approve_permission = get_or_create_permission(db_session, "members.approve")

    assign_role(db_session, user, role)
    grant_permission(db_session, role, approve_permission)
    db_session.flush()

    headers = make_auth_headers(user)

    # Gunakan member_id valid dari factory pada implementasi aktual.
    # Endpoint reject harus tetap ditolak karena permission berbeda.
    response = client.post("/members/1/reject", headers=headers)

    assert response.status_code == 403
