"""Unit tests for JwtTokenVerifier and verify_token_sync."""
from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import jwt

from src.config import settings
from src.mcp.auth import JwtTokenVerifier, verify_token_sync
from src.services.auth_service import create_access_token, register_user, revoke_token


def test_verify_valid_jwt(db):
    user = register_user(db, "jwt@test.com", "jwtuser", "JWT User", "pass1234")
    token = create_access_token(user.id)

    access = verify_token_sync(token, db=db)

    assert access is not None
    assert access.token == token
    assert access.subject == str(user.id)
    assert access.claims["user_id"] == user.id
    assert access.expires_at is not None


def test_verify_revoked_jwt_rejected(db):
    user = register_user(db, "revoked@test.com", "revuser", "Rev User", "pass1234")
    token = create_access_token(user.id)
    payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    revoke_token(db, payload["jti"])

    assert verify_token_sync(token, db=db) is None


def test_verify_password_changed_jwt_rejected(db):
    user = register_user(db, "pwchg@test.com", "pwuser", "PW User", "pass1234")
    old_iat = int((datetime.now(UTC) - timedelta(hours=2)).timestamp())
    old_exp = int((datetime.now(UTC) + timedelta(hours=1)).timestamp())
    token = jwt.encode(
        {"sub": str(user.id), "jti": "old-jti-123", "iat": old_iat, "exp": old_exp},
        settings.secret_key,
        algorithm="HS256",
    )
    user.password_changed_at = datetime.now(UTC) - timedelta(hours=1)
    db.commit()

    assert verify_token_sync(token, db=db) is None


def test_verify_expired_jwt_rejected(db):
    user = register_user(db, "exp@test.com", "expuser", "Exp User", "pass1234")
    expired = jwt.encode(
        {
            "sub": str(user.id),
            "jti": "exp-jti",
            "iat": int((datetime.now(UTC) - timedelta(minutes=10)).timestamp()),
            "exp": int((datetime.now(UTC) - timedelta(minutes=5)).timestamp()),
        },
        settings.secret_key,
        algorithm="HS256",
    )

    assert verify_token_sync(expired, db=db) is None


def test_verify_missing_user_and_invalid_tokens_rejected(db):
    missing_user_token = create_access_token(999999)
    assert verify_token_sync(missing_user_token, db=db) is None
    assert verify_token_sync("", db=db) is None
    assert verify_token_sync("   ", db=db) is None
    assert verify_token_sync("bad.jwt.sig", db=db) is None


def test_verifier_async_wrapper(db):
    user = register_user(db, "async@test.com", "asyncuser", "Async User", "pass1234")
    token = create_access_token(user.id)
    verifier = JwtTokenVerifier()

    with patch("src.mcp.auth.SessionLocal", return_value=db), patch.object(db, "close"):
        result = asyncio.run(verifier.verify_token(token))

    assert result is not None
    assert result.claims["user_id"] == user.id
