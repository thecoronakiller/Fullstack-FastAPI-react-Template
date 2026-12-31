"""FastMCP Bearer JWT verifier matching the API's authentication rules."""
from __future__ import annotations

import asyncio
from datetime import UTC

import jwt
from fastmcp.server.auth import AccessToken, TokenVerifier
from jwt.exceptions import InvalidTokenError
from sqlalchemy.orm import Session

from src.config import settings
from src.db.session import SessionLocal
from src.models.user import User
from src.services.auth_service import is_token_revoked


def _verify_jwt(token: str, db: Session) -> AccessToken | None:
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=["HS256"],
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
            options={"require": ["exp", "sub", "jti", "iat", "tv", "type", "iss", "aud"]},
        )
        if payload["type"] != "access":
            return None
        user_id = int(payload["sub"])
        jti = str(payload["jti"])
        iat = int(payload["iat"])
        token_version = int(payload["tv"])
        expires_at = int(payload["exp"])
    except (InvalidTokenError, KeyError, TypeError, ValueError):
        return None

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        return None

    if token_version != user.token_version:
        return None

    if is_token_revoked(db, jti):
        return None

    if user.password_changed_at:
        pw_changed = user.password_changed_at
        if pw_changed.tzinfo is None:
            pw_changed = pw_changed.replace(tzinfo=UTC)
        if iat < int(pw_changed.timestamp()):
            return None

    return AccessToken(
        token=token,
        client_id=f"user:{user_id}",
        scopes=[],
        expires_at=expires_at,
        subject=str(user_id),
        claims={"user_id": user_id},
    )


def verify_token_sync(token: str, db: Session | None = None) -> AccessToken | None:
    """Validate a Bearer JWT against user state, revocation denylist, and password age."""
    cleaned = (token or "").strip()
    if not cleaned:
        return None

    owns_session = db is None
    session = db if db is not None else SessionLocal()
    try:
        return _verify_jwt(cleaned, session)
    finally:
        if owns_session:
            session.close()


class JwtTokenVerifier(TokenVerifier):
    """TokenVerifier accepting application Bearer JWTs."""

    async def verify_token(self, token: str) -> AccessToken | None:
        return await asyncio.to_thread(verify_token_sync, token)
