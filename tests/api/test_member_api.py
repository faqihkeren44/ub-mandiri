import pytest
from app.models.enums import MemberStatus
from tests.factories.user_factory import (
    create_user,
    get_or_create_role,
    get_or_create_permission,
    assign_role,
    grant_permission,
    make_auth_headers,
)
from tests.factories.member_factory import create_pending_member

def _user_with_permission(db_session, username: str, perm_code: str):
    user = create_user(db_session, username=username)
    role = get_or_create_role(db_session, f"ROLE_{perm_code.upper()}")
    permission = get_or_create_permission(db_session, perm_code)
    assign_role(db_session, user, role)
    grant_permission(db_session, role, permission)
    db_session.flush()
    return user

@pytest.mark.api
def test_list_pending_endpoint_returns_pending_members(client, db_session):
    actor = _user_with_permission(db_session, "api-viewer", "members.view_pending")
    member_user = create_user(db_session, username="pending-member-api")
    pending = create_pending_member(db_session, member_user)
    db_session.flush()

    response = client.get("/members/pending", headers=make_auth_headers(actor))
    assert response.status_code == 200
    ids = [item["id"] for item in response.json()]
    assert pending.id in ids

@pytest.mark.api
def test_approve_endpoint_requires_approve_permission_and_succeeds(
    client, db_session
):
    actor = _user_with_permission(db_session, "api-approver", "members.approve")
    member_user = create_user(db_session, username="api-member-approve")
    member = create_pending_member(db_session, member_user)
    db_session.flush()

    response = client.post(
        f"/members/{member.id}/approve",
        headers=make_auth_headers(actor),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ACTIVE"
    assert body["member_number"] is not None

@pytest.mark.api
def test_approve_endpoint_rejects_already_processed_or_missing_member(
    client, db_session
):
    actor = _user_with_permission(db_session, "api-approver-err", "members.approve")
    member_user = create_user(db_session, username="api-member-active")
    member = create_pending_member(
        db_session, member_user, status=MemberStatus.ACTIVE
    )
    db_session.flush()
    headers = make_auth_headers(actor)

    # 1. Sudah ACTIVE tidak boleh diproses ulang -> 400
    res_duplicate = client.post(f"/members/{member.id}/approve", headers=headers)
    assert res_duplicate.status_code == 400

    # 2. ID tidak ditemukan -> 400
    res_missing = client.post("/members/99999999/approve", headers=headers)
    assert res_missing.status_code == 400

@pytest.mark.api
def test_reject_endpoint_succeeds_with_reject_permission(client, db_session):
    actor = _user_with_permission(db_session, "api-rejector", "members.reject")
    member_user = create_user(db_session, username="api-member-reject")
    member = create_pending_member(db_session, member_user)
    db_session.flush()

    response = client.post(
        f"/members/{member.id}/reject",
        headers=make_auth_headers(actor),
    )

    assert response.status_code == 200
    assert response.json()["status"] == "REJECTED"