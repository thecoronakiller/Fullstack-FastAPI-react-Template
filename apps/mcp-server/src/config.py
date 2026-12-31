from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    api_url: str = "http://api:8000"
    allowed_hosts: str = ""
    allowed_origins: str = ""

    model_config = SettingsConfigDict(env_prefix="MCP_", extra="ignore")


settings = Settings()
