"""Application configuration settings and fail-closed security validation."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_JWT_SECRET_BYTES = 32


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Saans API"
    app_version: str = "0.1.0"
    app_env: str = "development"
    log_level: str = "INFO"

    database_url: str = ""
    database_url_sync: str = ""
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: str = "change-me-in-production"
    profile_encryption_key: str = "change-me-32-byte-base64-key"
    profile_encryption_key_id: str = "k1"
    profile_encryption_keys_json: str = ""

    openaq_api_key: str = ""
    waqi_api_token: str = ""
    llm_provider: str = "gemini"
    llm_api_key: str = ""
    llm_model: str = "gemini-2.5-flash"
    llm_user_daily_token_limit: int = 20_000
    llm_global_daily_token_limit: int = 200_000
    demo_reset_secret: str = "dev-demo-reset"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"


_PLACEHOLDER_JWT = "change-me-in-production"


def validate_security_config(settings: Settings | None = None) -> None:
    """Fail closed outside test mode if JWT_SECRET is placeholder or < 32 bytes."""
    cfg = settings or get_settings()
    if cfg.app_env in ("test", "testing"):
        return
    if not cfg.jwt_secret or cfg.jwt_secret == _PLACEHOLDER_JWT:
        raise RuntimeError("JWT_SECRET must be set to a non-placeholder value outside test mode.")
    if len(cfg.jwt_secret.encode("utf-8")) < MIN_JWT_SECRET_BYTES:
        raise RuntimeError("JWT_SECRET must be at least 32 bytes long outside test mode.")


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
