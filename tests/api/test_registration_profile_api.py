# tests/api/test_registration_profile_api.py
import pytest
from tests.factories.member_factory import registration_payload

@pytest.mark.api
def test_register_returns_registration_code(client, db_session):
    r = client.post("/members/register", json=registration_payload(db_session))
    assert r.status_code == 200
    assert r.json()["registration_code"].startswith("REG-")
    assert r.json()["member_number"] is None
    assert "identity_number" not in r.json()

@pytest.mark.api
@pytest.mark.parametrize("override", [
    {"identity_number": "123"},
    {"password": "hurufsaja"},
    {"phone_number": "12345"},
    {"birth_date": "2999-01-01"},
    {"consent": False},
])
def test_register_rejects_invalid_input(client, db_session, override):
    r = client.post("/members/register", json=registration_payload(db_session, **override))
    assert r.status_code == 422

@pytest.mark.api
def test_register_rejects_unknown_dkm(client, db_session):
    r = client.post("/members/register",
                    json=registration_payload(db_session, dkm_group_id=999999))
    assert r.status_code == 400