"""Application settings, read from environment variables (prefix ``CTIP_``)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

INSECURE_DEV_SECRET = "dev-only-secret-change-me-dev-only-secret"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CTIP_", env_file=".env", extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"

    database_url: str = "postgresql+psycopg://ctip:ctip@localhost:5432/ctip"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: SecretStr = SecretStr(INSECURE_DEV_SECRET)
    access_token_minutes: int = 15
    refresh_token_days: int = 14
    # Browsers only send a "Secure" cookie over HTTPS (localhost is exempt in most of them).
    cookie_secure: bool = False

    ctgov_base_url: str = "https://clinicaltrials.gov/api/v2"
    ctgov_page_size: int = Field(default=200, ge=1, le=1000)
    # ClinicalTrials.gov allows roughly 50 requests a minute per IP address; stay below that.
    ctgov_requests_per_minute: int = Field(default=40, ge=1)
    max_import_size: int = 5000

    # Plain-English questions are off until this key is set. Each question costs money, so there is
    # a daily limit per user and one for the whole site.
    anthropic_api_key: SecretStr = SecretStr("")
    question_model: str = "claude-haiku-5-5"
    questions_per_user_per_day: int = 30
    questions_per_day: int = 200

    cache_ttl_seconds: int = 600
    rate_limit_per_minute: int = 120
    auth_rate_limit_per_minute: int = 10

    @property
    def questions_enabled(self) -> bool:
        return bool(self.anthropic_api_key.get_secret_value())

    @model_validator(mode="after")
    def _require_real_secret_in_production(self) -> "Settings":
        secret = self.jwt_secret.get_secret_value()
        if self.environment == "production" and (secret == INSECURE_DEV_SECRET or len(secret) < 32):
            raise ValueError("CTIP_JWT_SECRET must be set to a random value of 32+ characters")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
