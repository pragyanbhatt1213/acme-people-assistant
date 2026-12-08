from functools import lru_cache
from pathlib import Path
from typing import Self

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        hide_input_in_errors=True,
    )

    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-2.5-flash"
    gemini_timeout_seconds: int = 30
    llm_total_deadline_seconds: int = 45
    llm_max_retries: int = 2
    llm_temperature: float = 0
    postgres_db: str = "acme"
    postgres_user: str = "acme_admin"
    postgres_password: SecretStr | None = None
    app_db_user: str = "acme_app"
    app_db_password: SecretStr | None = None
    database_url: SecretStr
    admin_database_url: SecretStr | None = None
    app_env: str = "dev"
    session_ttl_hours: int = 8
    mock_login_enabled: bool = True
    max_message_length: int = 500
    max_request_bytes: int = 8192
    chat_rate_limit_per_min: int = 10
    login_rate_limit_per_min: int = 5
    history_max_messages: int = 6
    hr_contact: str = "hr@acme.example"
    frontend_origin: str = "http://localhost:5173"
    log_level: str = "INFO"

    @model_validator(mode="after")
    def validate_gemini_deadlines(self) -> Self:
        if self.gemini_timeout_seconds < 10:
            raise ValueError(
                "GEMINI_TIMEOUT_SECONDS must be at least 10 seconds because the Gemini API "
                "rejects shorter request timeouts."
            )
        if self.llm_total_deadline_seconds < self.gemini_timeout_seconds:
            raise ValueError(
                "LLM_TOTAL_DEADLINE_SECONDS must be greater than or equal to "
                "GEMINI_TIMEOUT_SECONDS."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
