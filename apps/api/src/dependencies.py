import ipaddress
from datetime import UTC
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from slowapi import Limiter
from sqlalchemy.orm import Session

from src.config import settings
from src.db.session import get_db
from src.models.user import User
from src.services.auth_service import is_token_revoked

_TRUSTED_PROXY_NETS = (
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
)


def _is_trusted_proxy(peer: str) -> bool:
    if not peer:
        return False
    if peer in ("127.0.0.1", "::1", "localhost", "testclient"):
        return True
    try:
        ip_obj = ipaddress.ip_address(peer)
        mapped = getattr(ip_obj, "ipv4_mapped", None)
        if mapped is not None:
            ip_obj = mapped
        return any(ip_obj in net for net in _TRUSTED_PROXY_NETS)
    except ValueError:
        return False


def _get_client_ip(request: Request) -> str:
    """Resolve client IP from right to left, trusting X-Forwarded-For only from private/loopback proxies."""
    peer = request.client.host if request.client else ""
    if _is_trusted_proxy(peer):
        xff = request.headers.get("x-forwarded-for", "")
        rightmost_valid: str | None = None
        for part in reversed(xff.split(",")):
            candidate = part.strip()
            if not candidate:
                continue
            try:
                ipaddress.ip_address(candidate)
            except ValueError:
                break
            if rightmost_valid is None:
                rightmost_valid = candidate
            if not _is_trusted_proxy(candidate):
                return candidate
        if rightmost_valid is not None:
            return rightmost_valid
    return peer or "unknown"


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
            options={"require": ["exp", "sub", "jti", "iat"]},
        )
        user_id = int(payload["sub"])
        jti = str(payload["jti"])
        iat = int(payload["iat"])
    except (InvalidTokenError, KeyError, TypeError, ValueError):
        raise exc from None

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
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
