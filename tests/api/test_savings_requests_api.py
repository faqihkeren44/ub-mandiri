import pytest
from decimal import Decimal
from app.models.audit_log import AuditLog
from app.models.savings import SavingsRecord
from app.models.enums import SavingsType
from app.repositories import savings_repository
from tests.factories.user_factory import create_member_user, create_officer, make_auth_headers


@pytest.mark.api
def test_member_deposit_me_creates_pending_request_not_a_record(client, db_session):
    user, member = create_member_user(db_session, "req-member-1", "UB2026-101")

    r = client.post("/savings/deposit/me",
                    json={"savings_type": "SUKARELA", "amount": "50000"},
                    headers=make_auth_headers(user))

    assert r.status_code == 202
    body = r.json()
    assert body["status"] == "PENDING"
    assert body["member_id"] == member.id
    # BELUM ada transaksi, saldo belum berubah
    assert db_session.query(SavingsRecord).filter_by(member_id=member.id).count() == 0


@pytest.mark.api
def test_member_cannot_target_other_member_via_body(client, db_session):
    user_a, member_a = create_member_user(db_session, "idor-a", "UB2026-102")
    _user_b, member_b = create_member_user(db_session, "idor-b", "UB2026-103")

    r = client.post("/savings/deposit/me",
                    json={"member_id": member_b.id, "savings_type": "SUKARELA", "amount": "10000"},
                    headers=make_auth_headers(user_a))

    assert r.status_code == 202
    assert r.json()["member_id"] == member_a.id      # member_id di body diabaikan


@pytest.mark.api
def test_member_cannot_use_officer_endpoints(client, db_session):
    user, member = create_member_user(db_session, "no-officer", "UB2026-104")
    headers = make_auth_headers(user)

    assert client.post("/savings/deposit",
                       json={"member_id": member.id, "savings_type": "SUKARELA", "amount": "1000"},
                       headers=headers).status_code == 403
    assert client.get("/savings/requests/pending", headers=headers).status_code == 403


@pytest.mark.api
def test_approve_deposit_request_records_transaction_and_audit(client, db_session):
    user, member = create_member_user(db_session, "appr-member", "UB2026-105")
    officer = create_officer(db_session, "appr-officer", "savings.approve")
    req_id = client.post("/savings/deposit/me",
                         json={"savings_type": "SUKARELA", "amount": "75000"},
                         headers=make_auth_headers(user)).json()["id"]

    r = client.post(f"/savings/requests/{req_id}/approve", headers=make_auth_headers(officer))

    assert r.status_code == 200
    assert r.json()["status"] == "APPROVED"
    assert r.json()["processed_by_user_id"] == officer.id
    assert savings_repository.get_balance(db_session, member.id, SavingsType.SUKARELA) == Decimal("75000")

    actions = {
        (log.action, log.user_id)
        for log in db_session.query(AuditLog).filter(AuditLog.entity.in_(["savings_request", "savings_record"]))
    }
    assert ("REQUEST_DEPOSIT", user.id) in actions
    assert ("DEPOSIT", officer.id) in actions
    assert ("APPROVE_REQUEST", officer.id) in actions


@pytest.mark.api
def test_requester_cannot_approve_own_request(client, db_session):
    from tests.factories.user_factory import get_or_create_permission, grant_permission, get_or_create_role
    user, _member = create_member_user(db_session, "self-appr", "UB2026-106")
    # anggota ini juga diberi izin approve (kasus orang yang merangkap peran)
    role = get_or_create_role(db_session, "ANGGOTA")
    grant_permission(db_session, role, get_or_create_permission(db_session, "savings.approve"))
    db_session.flush()
    headers = make_auth_headers(user)
    req_id = client.post("/savings/deposit/me",
                         json={"savings_type": "SUKARELA", "amount": "5000"}, headers=headers).json()["id"]

    r = client.post(f"/savings/requests/{req_id}/approve", headers=headers)

    assert r.status_code == 400
    assert "sendiri" in r.json()["detail"]