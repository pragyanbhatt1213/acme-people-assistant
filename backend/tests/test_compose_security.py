import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_SEC_RUNTIME_backend_environment_has_no_admin_url_or_credentials() -> None:
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    backend_block = re.search(
        r"(?ms)^  backend:\n(.*?)(?=^  (?:seed|[a-z][a-z0-9_-]*):|\Z)",
        compose,
    )
    seed_block = re.search(
        r"(?ms)^  seed:\n(.*?)(?=^volumes:|\Z)",
        compose,
    )
    assert backend_block is not None
    assert seed_block is not None
    backend_service = backend_block.group(1)
    seed_service = seed_block.group(1)

    assert "env_file:" not in backend_service
    assert "ADMIN_DATABASE_URL" not in backend_service
    assert "POSTGRES_PASSWORD" not in backend_service
    assert re.search(r"(?m)^\s+APP_DB_PASSWORD:", backend_service) is None
    assert "ADMIN_DATABASE_URL:" in seed_service
    assert 'restart: "no"' in seed_service
    assert "service_completed_successfully" in backend_service


def test_compose_backend_passes_llm_settings_with_defaults() -> None:
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    backend_block = re.search(
        r"(?ms)^  backend:\n(.*?)(?=^  (?:seed|[a-z][a-z0-9_-]*):|\Z)",
        compose,
    )
    assert backend_block is not None
    backend_service = backend_block.group(1)

    expected_defaults = {
        "GEMINI_TIMEOUT_SECONDS": "30",
        "LLM_TOTAL_DEADLINE_SECONDS": "45",
        "LLM_MAX_RETRIES": "2",
        "LLM_TEMPERATURE": "0",
        "GEMINI_MODEL": "gemini-2.5-flash",
    }
    for variable, default in expected_defaults.items():
        expected = f"{variable}: ${{{variable}:-{default}}}"
        assert expected in backend_service
    assert "ADMIN_DATABASE_URL" not in backend_service
