import os
import pytest

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

# Pengaman wajib: pastikan test hanya jalan di container Docker test.
if os.getenv("APP_ENV") != "test":
    raise RuntimeError("Test hanya boleh dijalankan dengan APP_ENV=test")

from app.core.config import settings
from app.core.database import get_db
from app.main import app
from fastapi.testclient import TestClient

if "koperasi_test" not in settings.database_url or "test-db" not in settings.database_url:
    raise RuntimeError(
        "DATABASE_URL bukan database Docker test yang diharapkan. "
        "Test dibatalkan untuk mencegah akses ke database lain."
    )

test_engine = create_engine(settings.database_url, pool_pre_ping=True)
TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=test_engine,
)

@pytest.fixture()
def db_session():
    connection = test_engine.connect()
    transaction = connection.begin()

    session = TestingSessionLocal(bind=connection)
    nested = connection.begin_nested()

    @event.listens_for(session, "after_transaction_end")
    def restart_savepoint(sess, trans):
        nonlocal nested
        if trans.nested and not trans._parent.nested:
            nested = connection.begin_nested()

    try:
        yield session
    finally:
        session.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()

@pytest.fixture()
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
