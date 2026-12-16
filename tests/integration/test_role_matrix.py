# File: tests/integration/test_role_matrix.py (file baru)
import pytest
from sqlalchemy import text

from tests.factories.user_factory import (
    create_user, get_or_create_role, assign_role, make_auth_headers,
)

# Kesepakatan (bagian 1 dokumen Fase 5.2). Ditulis ulang di sini dengan sengaja.
EXPECTED = {
    "ANGGOTA": {
        "savings.view_own", "savings.deposit_own", "savings.withdraw_own",
    },
    "SEKRETARIS": {
        "members.view_pending", "members.view_all",
        "members.approve", "members.reject", "members.delete",
    },
    "BENDAHARA": {
        "members.view_all",
        "savings.deposit", "savings.withdraw", "savings.view_all",
        "savings.view_requests", "savings.approve", "savings.reject",
    },
    "KETUA_PENGURUS": {
        "members.view_pending", "members.view_all",
        "members.approve", "members.reject", "members.delete",
        "savings.deposit", "savings.withdraw", "savings.view_all",
        "savings.view_requests", "savings.approve", "savings.reject",
        "audit.view",
    },
    "PENGAWAS": {
        "members.view_pending", "members.view_all",
        "savings.view_all", "savings.view_requests",
        "audit.view",
    },
}

# SUPERADMIN tidak diubah di Fase 5.2: pastikan tidak ada yang hilang.
SUPERADMIN_MUST_KEEP = {
    "members.view_pending", "members.approve", "members.reject",
    "members.view_all", "members.delete",
    "savings.view_own", "savings.view_all", "savings.deposit", "savings.withdraw",
    "savings.view_requests", "savings.approve", "savings.reject", "audit.view",
}

# (method, path, body, permission yang seharusnya dibutuhkan)
# Id 999999 sengaja tidak ada: izin lolos -> 400/200/204 (apa pun selain 403); izin ditolak -> 403.
_LOKET_BODY = {"member_id": 999999, "savings_type": "SUKARELA", "amount": "1000"}
ENDPOINTS = [
    ("GET",    "/members/pending",                              None,        "members.view_pending"),
    ("GET",    "/members",                                      None,        "members.view_all"),
    ("POST",   "/members/999999/approve",                       None,        "members.approve"),
    ("POST",   "/members/999999/reject",                        None,        "members.reject"),
    ("DELETE", "/members/999999",                               None,        "members.delete"),
    ("POST",   "/savings/deposit",                              _LOKET_BODY, "savings.deposit"),
    ("POST",   "/savings/withdraw",                             _LOKET_BODY, "savings.withdraw"),
    ("GET",    "/savings/balance/999999?savings_type=SUKARELA", None,        "savings.view_all"),
    ("GET",    "/savings/requests/pending",                     None,        "savings.view_requests"),
    ("POST",   "/savings/requests/999999/approve",              None,        "savings.approve"),
    ("POST",   "/savings/requests/999999/reject",               None,        "savings.reject"),
    ("GET",    "/audit-logs",                                   None,        "audit.view"),
]


def _permissions_of_role(db_session, role_code: str) -> set[str]:
    rows = db_session.execute(text(
        "SELECT p.code FROM role_permissions rp "
        "JOIN roles r ON r.id = rp.role_id "
        "JOIN permissions p ON p.id = rp.permission_id "
        "WHERE r.code = :code"), {"code": role_code}).fetchall()
    return {row[0] for row in rows}


@pytest.mark.integration
@pytest.mark.parametrize("role_code", list(EXPECTED))
def test_role_has_exactly_the_agreed_permissions(db_session, role_code):
    actual = _permissions_of_role(db_session, role_code)
    assert actual == EXPECTED[role_code], (
        f"{role_code}: kurang={sorted(EXPECTED[role_code] - actual)} "
        f"berlebih={sorted(actual - EXPECTED[role_code])}"
    )


@pytest.mark.integration
def test_superadmin_keeps_its_existing_permissions(db_session):
    actual = _permissions_of_role(db_session, "SUPERADMIN")
    assert SUPERADMIN_MUST_KEEP <= actual, f"SUPERADMIN kehilangan: {sorted(SUPERADMIN_MUST_KEEP - actual)}"


@pytest.mark.integration
def test_anggota_has_no_officer_permissions(db_session):
    forbidden = {"savings.deposit", "savings.withdraw", "savings.approve", "savings.reject",
                 "members.approve", "members.delete", "audit.view"}
    assert not (_permissions_of_role(db_session, "ANGGOTA") & forbidden)


def _check_endpoints(client, headers, granted: set[str]) -> list[str]:
    mismatches = []
    for method, path, body, required in ENDPOINTS:
        response = client.request(method, path, json=body, headers=headers)
        allowed = required in granted
        if allowed and response.status_code == 403:
            mismatches.append(f"{method} {path}: seharusnya DIIZINKAN ({required}) tapi 403")
        if not allowed and response.status_code != 403:
            mismatches.append(f"{method} {path}: seharusnya DITOLAK ({required}) tapi {response.status_code}")
    return mismatches


@pytest.mark.integration
@pytest.mark.api
@pytest.mark.parametrize("role_code", list(EXPECTED))
def test_endpoint_access_matches_role_matrix(client, db_session, role_code):
    user = create_user(db_session, username=f"matrix-{role_code.lower()}")
    assign_role(db_session, user, get_or_create_role(db_session, role_code))
    db_session.commit()

    mismatches = _check_endpoints(client, make_auth_headers(user), EXPECTED[role_code])

    assert not mismatches, "\n".join(mismatches)


@pytest.mark.integration
@pytest.mark.api
def test_user_with_two_roles_gets_union_of_permissions(client, db_session):
    user = create_user(db_session, username="matrix-union")
    for code in ("SEKRETARIS", "BENDAHARA"):
        assign_role(db_session, user, get_or_create_role(db_session, code))
    db_session.commit()

    granted = EXPECTED["SEKRETARIS"] | EXPECTED["BENDAHARA"]
    mismatches = _check_endpoints(client, make_auth_headers(user), granted)

    assert not mismatches, "\n".join(mismatches)


@pytest.mark.integration
@pytest.mark.api
def test_user_without_any_role_is_denied_everywhere(client, db_session):
    user = create_user(db_session, username="matrix-no-role")
    db_session.commit()

    mismatches = _check_endpoints(client, make_auth_headers(user), granted=set())

    assert not mismatches, "\n".join(mismatches)