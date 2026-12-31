import jwt
import pytest
from pydantic import ValidationError

from src.config import Settings, settings
from src.services.auth_service import (
    create_access_token,
    hash_password,
    is_token_revoked,
    revoke_token,
    verify_password,
)


def test_password_hashing_and_verification():
    hashed = hash_password("super-secret-pass")
    assert hashed != "super-secret-pass"
    assert verify_password("super-secret-pass", hashed) is True
    assert verify_password("wrong-password", hashed) is False


def test_create_access_token_claims():
    token = create_access_token(user_id=42)
    payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    assert payload["sub"] == "42"
    assert "jti" in payload
    assert "exp" in payload
    assert "iat" in payload


def test_revoke_token_idempotent(db):
    assert is_token_revoked(db, "jti-123") is False
    revoke_token(db, "jti-123")
    assert is_token_revoked(db, "jti-123") is True
    revoke_token(db, "jti-123")
    assert is_token_revoked(db, "jti-123") is True


def test_settings_rejects_weak_secret_and_wildcard_cors():
    with pytest.raises(ValidationError):
        Settings(database_url="sqlite:///:memory:", secret_key="short", environment="production")
    with pytest.raises(ValidationError):
        Settings(
            database_url="sqlite:///:memory:",
            secret_key="a" * 32,
            environment="production",
            cors_origins="*",
        )
    normalized = Settings(
        database_url="postgresql://u:p@db:5432/app",
        secret_key="a" * 32,
        environment="production",
        cors_origins="https://app.example.com",
    )
    assert normalized.database_url.startswith("postgresql+psycopg2://")
