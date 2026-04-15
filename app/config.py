from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    bot_token: str = ""
    # HTTP(S) или SOCKS5 к Telegram (если прямой доступ к api.telegram.org закрыт)
    telegram_proxy: str = ""
    skip_bot: int = 0  # 1 — не запускать long polling в этом процессе
    # 0 — polling только если не skip_bot; в Docker API обычно 0 (отдельный сервис bot)
    telegram_polling_in_api: int = 1
    database_url: str
    mongodb_url: str = "mongodb://mongo:27017"
    mongodb_db: str = "app"

    admin_token: str = "change-me-in-production"

    external_api_url: str = ""
    external_api_key: str = ""

    app_env: str = "development"

    # 1 — слушать канал ticket_events (pg_notify из триггера) и обрабатывать в фоне
    enable_pg_notify: int = 1

    # CORS для Vite dev (через запятую)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"


@lru_cache
def get_settings() -> Settings:
    return Settings()
