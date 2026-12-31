"""Shared fixtures for all backend tests.

Uses an in-memory SQLite database so tests run fast without PostgreSQL.
Each test function receives a fresh, isolated database.
"""
import os

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-only-secret-key-at-least-32-characters-long")
os.environ["RATE_LIMIT_PER_MINUTE"] = "1000"
os.environ["API_RATE_LIMIT_PER_MINUTE"] = "1000"
os.environ["ENVIRONMENT"] = "testing"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import src.models  # noqa: F401 — ensures all models register with Base.metadata
from src.db.base import Base
from src.db.session import get_db
from src.main import app
from src.security.rate_limit import reset_rate_limits

SQLITE_URL = "sqlite:///:memory:"

_REG_PAYLOAD = {
    "email": "test@example.com",
    "username": "testuser",
    "name": "Test User",
    "password": "password123",
}


@pytest.fixture(autouse=True)
def _reset_limits():
    reset_rate_limits()
    yield
    reset_rate_limits()


@pytest.fixture()
def engine():
    _engine = create_engine(
        SQLITE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=_engine, checkfirst=True)
    yield _engine
    Base.metadata.drop_all(bind=_engine, checkfirst=True)


@pytest.fixture()
def db(engine):
    session_factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = session_factory()
    yield session
    session.rollback()
    session.close()


@pytest.fixture()
def client(db):
    def _override():
        yield db

    app.dependency_overrides[get_db] = _override
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def auth_headers(client):
    resp = client.post("/api/auth/register", json=_REG_PAYLOAD)
    assert resp.status_code == 201, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture()
def reg_payload():
    return _REG_PAYLOAD.copy()
