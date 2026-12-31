from datetime import UTC
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from slowapi import Limiter
from sqlalchemy.orm import Session

from src.config import settings
from src.db.session import get_db
from src.models.user import User
from src.security.rate_limit import get_client_ip, is_trusted_proxy
from src.services.auth_service import is_token_revoked

# Backward-compatible aliases used by unit tests.
_is_trusted_proxy = is_trusted_proxy
_get_client_ip = get_client_ip

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")
limiter = Limiter(key_func=_get_client_ip)


class CurrentUser:
    def __init__(self, user_id: int, user: User):
        self.user_id = user_id
        self.user = user


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Session = Depends(get_db),
) -> CurrentUser:
    exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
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
            raise exc
        user_id = int(payload["sub"])
        jti = str(payload["jti"])
        iat = int(payload["iat"])
        token_version = int(payload["tv"])
    except (InvalidTokenError, KeyError, TypeError, ValueError):
        raise exc from None

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise exc

    if token_version != user.token_version:
        raise exc

    if is_token_revoked(db, jti):
        raise exc

    if user.password_changed_at:
        pw_changed = user.password_changed_at
        if pw_changed.tzinfo is None:
            pw_changed = pw_changed.replace(tzinfo=UTC)
        if iat < int(pw_changed.timestamp()):
            raise exc

    return CurrentUser(user_id=user.id, user=user)


AuthDep = Annotated[CurrentUser, Depends(get_current_user)]
