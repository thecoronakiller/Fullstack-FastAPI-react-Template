from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings

_WEAK_SECRET_KEYS = frozenset({
    "",
    "change-me-in-production",
    "secret",
    "changeme",
})


class Settings(BaseSettings):
    database_url: str
    secret_key: str
    environment: str = "production"
    access_token_expire_minutes: int = 60
    rate_limit_per_minute: int = 10
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @field_validator("database_url", mode="after")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        if v.startswith("postgresql://"):
            return v.replace("postgresql://", "postgresql+psycopg2://", 1)
        return v

    @model_validator(mode="after")
    def validate_secrets(self) -> "Settings":
        cleaned = self.secret_key.strip()
        if cleaned.lower() in _WEAK_SECRET_KEYS or len(cleaned) < 32:
            raise ValueError("SECRET_KEY must be a strong custom value (>= 32 characters)")
        if self.is_production and "*" in self.cors_origin_list:
            raise ValueError("Wildcard CORS origin '*' is not allowed in production")
        return self

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()  # type: ignore[call-arg]
