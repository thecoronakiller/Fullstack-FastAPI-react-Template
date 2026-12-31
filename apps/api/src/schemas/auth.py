import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

_EMAIL_RE = re.compile(
    r"^[a-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@"
    r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    r"(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$"
)


def _check_bcrypt_byte_limit(password: str) -> str:
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password must be at most 72 bytes")
    return password


def validate_new_password(password: str) -> str:
    _check_bcrypt_byte_limit(password)
    if not password.strip():
        raise ValueError("Password must not be whitespace-only")
    if any(ord(c) < 32 or ord(c) == 127 for c in password):
        raise ValueError("Password must not contain control characters")
    return password


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=254)
    username: str = Field(min_length=3, max_length=100)
    name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=8, max_length=72)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if (
            len(cleaned) > 254
            or any(ord(c) < 32 or ord(c) == 127 or c.isspace() for c in cleaned)
            or ".." in cleaned
            or not _EMAIL_RE.fullmatch(cleaned)
        ):
            raise ValueError("Invalid email address")
        return cleaned

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned.replace("_", "").replace("-", "").isalnum():
            raise ValueError("Username may only contain letters, numbers, hyphens, and underscores")
        if len(cleaned) < 3:
            raise ValueError("Username must be at least 3 characters")
        return cleaned.lower()

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Name must not be blank")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        return validate_new_password(v)


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=72)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if any(ord(c) < 32 or ord(c) == 127 or c.isspace() for c in cleaned):
            raise ValueError("Invalid email address")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        return _check_bcrypt_byte_limit(v)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
