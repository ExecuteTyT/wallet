from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class BotSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    bot_token: str = "000000:test-token"
    bot_username: str = "hisab_dev_bot"
    miniapp_url: str = "http://localhost:5173"
    log_level: str = "INFO"


def get_settings() -> BotSettings:
    return BotSettings()
