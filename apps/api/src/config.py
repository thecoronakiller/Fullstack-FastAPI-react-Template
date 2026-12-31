import ipaddress

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings

_WEAK_SECRET_KEYS = frozenset({
    "",
    "change-me-in-production",
    "secret",
    "changeme",
})

_ALLOWED_ENVIRONMENTS = frozenset({
    "production",
    "development",
    "testing",
})


class Settings(BaseSettings):
    database_url: str
    secret_key: str
    environment: str = "production"
    access_token_expire_minutes: int = 60
    rate_limit_per_minute: int = 10
    api_rate_limit_per_minute: int = 120
    max_request_body_bytes: int = 1_048_576
    trusted_proxies: str = "127.0.0.1/32,::1/128,172.16.0.0/12"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    jwt_issuer: str = "fullstack-template-api"
    jwt_audience: str = "fullstack-template-client"

    @property
    def is_production(self) -> bool:
        return self.environment not in {"development", "testing"}

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def trusted_proxy_networks(self) -> tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]:
        networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = []
        for entry in self.trusted_proxies.split(","):
            cleaned = entry.strip()
            if cleaned:
                networks.append(ipaddress.ip_network(cleaned, strict=False))
        return tuple(networks)

    @field_validator("database_url", mode="after")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        if v.startswith("postgresql://"):
            return v.replace("postgresql://", "postgresql+psycopg2://", 1)
        return v

    @field_validator("environment", mode="after")
    @classmethod
    def validate_environment(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if cleaned not in _ALLOWED_ENVIRONMENTS:
            allowed = ", ".join(sorted(_ALLOWED_ENVIRONMENTS))
            raise ValueError(f"ENVIRONMENT must be one of: {allowed}")
        return cleaned

    @field_validator("max_request_body_bytes", mode="after")
    @classmethod
    def validate_max_request_body_bytes(cls, v: int) -> int:
        if v < 1024:
            raise ValueError("MAX_REQUEST_BODY_BYTES must be at least 1024")
        return v

    @model_validator(mode="after")
    def validate_secrets(self) -> Settings:
        cleaned = self.secret_key.strip()
        if cleaned.lower() in _WEAK_SECRET_KEYS or len(cleaned) < 32:
            raise ValueError("SECRET_KEY must be a strong custom value (>= 32 characters)")
        self.secret_key = cleaned
        if self.is_production and "*" in self.cors_origin_list:
            raise ValueError("Wildcard CORS origin '*' is not allowed in production")
        # Fail fast if any entry in TRUSTED_PROXIES is invalid CIDR/IP syntax.
        _ = self.trusted_proxy_networks
        return self

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()  # type: ignore[call-arg]
