import uuid
from datetime import UTC, datetime
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from jwt.exceptions import InvalidTokenError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.config import settings
from src.db.session import get_db
from src.dependencies import AuthDep, limiter, oauth2_scheme
from src.schemas.auth import LoginRequest, RegisterRequest, Token
from src.schemas.user import PasswordChange, UserOut, UserUpdate
from src.security.rate_limit import hit_rate_limit
from src.services.auth_service import (
    authenticate_user,
    create_access_token,
    hash_password,
    register_user,
    revoke_token,
    verify_password,
)

router = APIRouter()
_AUTH_RATE_LIMIT = (
    f"{settings.rate_limit_per_minute}/minute"
    if settings.is_production
    else f"{max(settings.rate_limit_per_minute, 120)}/minute"
)


def _extract_valid_jti(token: str) -> str | None:
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=["HS256"],
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
            options={"require": ["exp", "sub", "jti", "iat", "type", "iss", "aud"]},
        )
        if payload.get("type") != "access":
            return None
        raw_jti = payload.get("jti")
        if not isinstance(raw_jti, str) or len(raw_jti) > 36:
            return None
        return str(uuid.UUID(raw_jti))
    except (InvalidTokenError, ValueError, TypeError):
        return None


def _enforce_account_limit(namespace: str, key: str) -> None:
    if not hit_rate_limit(namespace, key, _AUTH_RATE_LIMIT):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Please try again later.",
            headers={"Retry-After": "60"},
        )


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
@limiter.limit(_AUTH_RATE_LIMIT)
def register(request: Request, data: RegisterRequest, db: Session = Depends(get_db)):
    try:
        user = register_user(db, data.email, data.username, data.name, data.password)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email or username already taken") from exc
    return Token(access_token=create_access_token(user.id, token_version=user.token_version))


@router.post("/login", response_model=Token)
@limiter.limit(_AUTH_RATE_LIMIT)
def login(request: Request, data: LoginRequest, db: Session = Depends(get_db)):
    _enforce_account_limit("login-account", data.email)
    user = authenticate_user(db, data.email, data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    return Token(access_token=create_access_token(user.id, token_version=user.token_version))


@router.get("/me", response_model=UserOut)
def get_me(current: AuthDep):
    return current.user


@router.patch("/me", response_model=UserOut)
@limiter.limit(_AUTH_RATE_LIMIT)
def update_me(request: Request, data: UserUpdate, current: AuthDep, db: Session = Depends(get_db)):
    user = current.user
    if data.name is not None:
        user.name = data.name
    if data.username is not None:
        user.username = data.username
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already taken") from exc
    return user


@router.post("/me/password", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(_AUTH_RATE_LIMIT)
def change_password(
    request: Request,
    data: PasswordChange,
    current: AuthDep,
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Session = Depends(get_db),
):
    _enforce_account_limit("password-account", str(current.user_id))
    user = current.user
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    if data.new_password == data.current_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must differ from current password",
        )
    user.password_hash = hash_password(data.new_password)
    user.password_changed_at = datetime.now(UTC).replace(microsecond=0)
    user.token_version = (user.token_version or 0) + 1
    db.commit()
    jti = _extract_valid_jti(token)
    if jti:
        revoke_token(db, jti)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(_AUTH_RATE_LIMIT)
def logout(request: Request, token: Annotated[str, Depends(oauth2_scheme)], db: Session = Depends(get_db)):
    jti = _extract_valid_jti(token)
    if jti:
        revoke_token(db, jti)
    return None
