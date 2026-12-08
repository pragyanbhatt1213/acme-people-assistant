import pytest
from pydantic import ValidationError

from app.core.config import Settings

_DATABASE_URL = "postgresql+psycopg://user:password@localhost/acme"


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "database_url": _DATABASE_URL,
    }
    values.update(overrides)
    return Settings(**values)


def test_settings_reject_gemini_timeout_below_api_minimum_without_leaking_secret() -> None:
    secret = "private-api-key-value"
    with pytest.raises(ValidationError) as error:
        _settings(gemini_timeout_seconds=8, gemini_api_key=secret)

    rendered = str(error.value)
    assert "GEMINI_TIMEOUT_SECONDS" in rendered
    assert "at least 10 seconds" in rendered
    assert secret not in rendered


def test_settings_accept_gemini_timeout_at_api_minimum() -> None:
    settings = _settings(gemini_timeout_seconds=10)

    assert settings.gemini_timeout_seconds == 10
    assert settings.llm_total_deadline_seconds == 45


def test_settings_use_gemini_deadline_defaults() -> None:
    settings = _settings()

    assert settings.gemini_timeout_seconds == 30
    assert settings.llm_total_deadline_seconds == 45
    assert Settings.model_config["hide_input_in_errors"] is True


def test_settings_reject_total_deadline_shorter_than_gemini_timeout() -> None:
    with pytest.raises(ValidationError) as error:
        _settings(gemini_timeout_seconds=30, llm_total_deadline_seconds=29)

    rendered = str(error.value)
    assert "LLM_TOTAL_DEADLINE_SECONDS" in rendered
    assert "GEMINI_TIMEOUT_SECONDS" in rendered
