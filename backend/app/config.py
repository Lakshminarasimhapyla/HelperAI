from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_database: str = "helperai"
    mongodb_server_selection_timeout_ms: int = Field(default=5000, ge=1000, le=60000)
    mongodb_connect_timeout_ms: int = Field(default=5000, ge=1000, le=60000)
    mongodb_socket_timeout_ms: int = Field(default=15000, ge=1000, le=120000)
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    tavily_api_key: str | None = None
    web_search_enabled: bool = False
    web_search_daily_limit: int = Field(default=5, ge=0, le=5)
    cors_origins: str = "http://localhost:5173"
    jwt_secret_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("JWT_SECRET", "JWT_SECRET_KEY"),
    )
    jwt_algorithm: str = "HS256"
    jwt_expiration_minutes: int = 60 * 24
    auth_cookie_secure: bool = False
    chat_rate_limit_per_minute: int = Field(default=12, ge=1, le=120)
    login_rate_limit: int = Field(default=10, ge=1, le=100)
    login_rate_window_seconds: int = Field(default=900, ge=60, le=86400)
    register_rate_limit: int = Field(default=5, ge=1, le=100)
    register_rate_window_seconds: int = Field(default=3600, ge=60, le=86400)

    model_config = SettingsConfigDict(
        env_file=(BACKEND_DIR / ".env", BACKEND_DIR / ".env.local"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

@lru_cache
def get_settings() -> Settings:
    return Settings()
