import pytest
from tests.factories.user_factory import create_user

@pytest.mark.api
def test_login_success(client, db_session):
    create_user(
        db_session,
        username="login-test",
        password="StrongTestPassword123!",
    )
    db_session.flush()

    response = client.post(
        "/auth/login",
        json={
            "username": "login-test",
            "password": "StrongTestPassword123!",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["access_token"]
    assert body["token_type"].lower() == "bearer"

@pytest.mark.api
def test_login_wrong_password_returns_generic_error(client, db_session):
    create_user(
        db_session,
        username="known-user",
        password="CorrectPassword123!",
    )
    db_session.flush()

    response = client.post(
        "/auth/login",
        json={
            "username": "known-user",
            "password": "WrongPassword123!",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Username atau password salah"

@pytest.mark.api
def test_login_unknown_username_returns_same_generic_error(client):
    response = client.post(
        "/auth/login",
        json={
            "username": "unknown-user",
            "password": "AnyPassword123!",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Username atau password salah"
