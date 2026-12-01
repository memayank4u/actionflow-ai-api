from __future__ import annotations

import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Point tests to isolated test DB before importing app settings/session
TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "mysql+pymysql://root:@127.0.0.1:3306/actionflow_ai_test",
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["APP_ENV"] = "test"
os.environ["AI_PROVIDER"] = "mock"

import app.models  # noqa: F401
from app.core.config import get_settings
from app.core.rate_limit import rate_limiter
from app.db.session import Base, get_db
from app.main import app as fastapi_app

get_settings.cache_clear()

test_engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
TestingSessionLocal = sessionmaker(
    bind=test_engine, autocommit=False, autoflush=False, expire_on_commit=False
)


@pytest.fixture(scope="session", autouse=True)
def setup_test_database() -> Generator[None, None, None]:
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(autouse=True)
def clean_tables() -> Generator[None, None, None]:
    rate_limiter.reset()
    yield
    with test_engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    fastapi_app.dependency_overrides[get_db] = override_get_db
    with TestClient(fastapi_app) as test_client:
        yield test_client
    fastapi_app.dependency_overrides.clear()


def register_and_login(
    client: TestClient,
    *,
    name: str = "Test User",
    email: str = "user1@example.com",
    password: str = "StrongPass123!",
    timezone: str = "Asia/Kolkata",
) -> tuple[dict[str, str], dict]:
    res = client.post(
        "/auth/register",
        json={
            "name": name,
            "email": email,
            "password": password,
            "timezone": timezone,
        },
    )
    assert res.status_code == 201, res.text
    body = res.json()
    headers = {"Authorization": f"Bearer {body['access_token']}"}
    return headers, body["user"]
