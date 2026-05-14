from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: Literal["dev", "prod", "test"] = "dev"
    app_name: str = "hisab"
    app_tz: str = "Europe/Moscow"
    log_level: str = "INFO"

    bot_token: str = "000000:test-token"
    bot_username: str = "hisab_dev_bot"
    miniapp_url: str = "http://localhost:5173"

    postgres_dsn: str = "postgresql+asyncpg://hisab:hisab_dev_password@localhost:5432/hisab"
    redis_url: str = "redis://localhost:6379/0"

    init_data_ttl_sec: int = 300
    integration_enc_key: str = "base64:replace-me"
    secret_key: str = "replace-me"

    sentry_dsn_backend: str = ""
    sentry_dsn_frontend: str = ""

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    yookassa_trusted_cidrs: list[str] = Field(
        default_factory=lambda: [
            "185.71.76.0/27",
            "185.71.77.0/27",
            "77.75.153.0/25",
            "77.75.156.11/32",
            "77.75.156.35/32",
            "77.75.154.128/25",
            "2a02:5180::/32",
        ]
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_prod(self) -> bool:
        return self.app_env == "prod"


@lru_cache
def get_settings() -> Settings:
    return Settings()
