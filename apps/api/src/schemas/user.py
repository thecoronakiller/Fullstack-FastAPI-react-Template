from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.schemas.auth import _check_bcrypt_byte_limit, validate_new_password


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    username: str
    name: str
    created_at: datetime


class UserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=255)
    username: str | None = Field(default=None, min_length=3, max_length=100)

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Name must not be blank")
        return cleaned

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned.replace("_", "").replace("-", "").isalnum():
            raise ValueError("Username may only contain letters, numbers, hyphens, and underscores")
        if len(cleaned) < 3:
            raise ValueError("Username must be at least 3 characters")
        return cleaned.lower()


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1, max_length=72)
    new_password: str = Field(min_length=8, max_length=72)

    @field_validator("current_password")
    @classmethod
    def validate_current_password(cls, v: str) -> str:
        return _check_bcrypt_byte_limit(v)

    @field_validator("new_password")
    @classmethod
    def validate_new_password_field(cls, v: str) -> str:
        return validate_new_password(v)
