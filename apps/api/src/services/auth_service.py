import time
import uuid
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.config import settings
from src.models.revoked_token import RevokedToken
from src.models.user import User

_DUMMY_HASH: str = bcrypt.hashpw(b"dummy-timing-equalizer", bcrypt.gensalt()).decode()
_PRUNE_INTERVAL_SECONDS = 300.0
_last_prune_monotonic: float = 0.0


def hash_password(password: str) -> str:
    raw = password.encode("utf-8")
    if len(raw) > 72:
        raise ValueError("Password must be at most 72 bytes")
    return bcrypt.hashpw(raw, bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    raw = plain.encode("utf-8")
    if len(raw) > 72:
        return False
    return bcrypt.checkpw(raw, hashed.encode("utf-8"))


def create_access_token(user_id: int, token_version: int = 0) -> str:
    now = datetime.now(UTC)
    expire = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {
        "sub": str(user_id),
        "exp": expire,
        "jti": str(uuid.uuid4()),
        "iat": now,
        "tv": token_version,
        "type": "access",
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def is_token_revoked(db: Session, jti: str) -> bool:
    return db.query(RevokedToken).filter(RevokedToken.jti == jti).first() is not None


def revoke_token(db: Session, jti: str) -> None:
    global _last_prune_monotonic
    now_mono = time.monotonic()
    if now_mono - _last_prune_monotonic >= _PRUNE_INTERVAL_SECONDS:
        cutoff = datetime.now(UTC) - timedelta(minutes=settings.access_token_expire_minutes + 60)
        db.query(RevokedToken).filter(RevokedToken.revoked_at < cutoff).delete(synchronize_session=False)
        _last_prune_monotonic = now_mono
    if not is_token_revoked(db, jti):
        db.add(RevokedToken(jti=jti))
    try:
        db.commit()
    except IntegrityError:
        # Concurrent logout with the same jti already inserted the row
        db.rollback()


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    normalized = email.strip().lower()
    user = db.query(User).filter(User.email == normalized).first()
    if not user:
        # Equalize response timing to mitigate email enumeration
        verify_password(password, _DUMMY_HASH)
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


def register_user(db: Session, email: str, username: str, name: str, password: str) -> User:
    user = User(
        email=email.strip().lower(),
        username=username.strip().lower(),
        name=name.strip(),
        password_hash=hash_password(password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
