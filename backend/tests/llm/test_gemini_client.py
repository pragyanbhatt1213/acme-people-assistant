from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from types import SimpleNamespace

import pytest
from google.genai import errors

from app.core.config import Settings
from app.core.logging import JsonFormatter
from app.llm.client import (
    LLMConfigError,
    LLMEmptyResponse,
    LLMMalformedResponse,
    LLMRateLimited,
    LLMSafetyBlocked,
    LLMServerError,
    LLMTimeout,
    LLMUnavailable,
    ModelPreference,
)
from app.llm.gemini_client import (
    _CALL_SEMAPHORE,
    GeminiClient,
    _SDKFunctionCall,
    _SDKRequest,
    _SDKResult,
)
from app.llm.tools import TOOL_NAMES
from app.schemas.llm import GetMyProfile

POLICY_REFS = [SimpleNamespace(section_id="CASUAL_QUOTA", title="Casual leave")]
_HTTPX2_READ_TIMEOUT = type("ReadTimeout", (Exception,), {"__module__": "httpx2"})
_HTTPX2_CONNECT_ERROR = type("ConnectError", (Exception,), {"__module__": "httpx2"})


@dataclass
class FakeClock:
    now: float = 0.0
    sleeps: list[float] = field(default_factory=list)

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "gemini_api_key": "test-key-not-for-logs",
        "database_url": "postgresql+psycopg://user:password@localhost/acme",
        "llm_max_retries": 2,
        "llm_total_deadline_seconds": 45,
        "gemini_timeout_seconds": 30,
        "llm_temperature": 0,
    }
    values.update(overrides)
    return Settings(**values)


def _profile_result() -> _SDKResult:
    return _SDKResult(
        has_candidates=True,
        function_calls=(_SDKFunctionCall("get_my_profile", {}),),
        prompt_block_reason=None,
        safety_finish=False,
    )


def _run_with_script(
    monkeypatch: pytest.MonkeyPatch,
    outcomes: list[_SDKResult | Exception],
    *,
    settings: Settings | None = None,
    clock: FakeClock | None = None,
    jitter: float = 0,
) -> tuple[GeminiClient, list[_SDKRequest], FakeClock]:
    fake_clock = clock or FakeClock()
    client = GeminiClient(
        settings or _settings(),
        clock=fake_clock,
        sleep=fake_clock.sleep,
        jitter=lambda: jitter,
    )
    requests: list[_SDKRequest] = []
    remaining = iter(outcomes)

    def fake_call(request: _SDKRequest) -> _SDKResult:
        requests.append(request)
        outcome = next(remaining)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(client, "_call_sdk", fake_call)
    return client, requests, fake_clock


def _decide(
    client: GeminiClient, *, model_preference: ModelPreference = "primary"
):
    return client.decide(
        user_messages=["show my profile"],
        policy_refs=POLICY_REFS,
        model_preference=model_preference,
    )


def test_LLM_01_rate_limit_retries_and_honors_retry_after(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, requests, clock = _run_with_script(
        monkeypatch, [LLMRateLimited(retry_after=0.25), _profile_result()]
    )
    assert isinstance(_decide(client), GetMyProfile)
    assert len(requests) == 2
    assert clock.sleeps == [0.25]
    assert client.last_attempt_count == 2


def test_LLM_01_retry_after_must_fit_total_deadline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, requests, clock = _run_with_script(
        monkeypatch,
        [LLMRateLimited(retry_after=11.0), _profile_result()],
        settings=_settings(gemini_timeout_seconds=10, llm_total_deadline_seconds=10),
    )
    with pytest.raises(LLMUnavailable):
        _decide(client)
    assert len(requests) == 1
    assert clock.sleeps == []


def test_LLM_02_server_error_retries_then_succeeds(monkeypatch: pytest.MonkeyPatch) -> None:
    client, requests, clock = _run_with_script(monkeypatch, [LLMServerError(), _profile_result()])
    assert isinstance(_decide(client), GetMyProfile)
    assert len(requests) == 2
    assert clock.sleeps == [0.5]


@pytest.mark.parametrize(
    ("primary_model", "alternate_model"),
    [
        ("gemini-3.1-flash-lite", "gemini-3.5-flash-lite"),
        ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite"),
    ],
)
def test_LLM_02_explicit_alternate_choice_uses_other_lite_model(
    primary_model: str,
    alternate_model: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, requests, _clock = _run_with_script(
        monkeypatch,
        [LLMServerError(), _profile_result()],
        settings=_settings(gemini_model=primary_model),
    )

    assert isinstance(_decide(client, model_preference="alternate"), GetMyProfile)
    assert [request.model for request in requests] == [alternate_model, alternate_model]
    assert client.last_attempt_count == 2


def test_LLM_02_primary_retries_do_not_switch_models_automatically(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    primary_model = "gemini-3.1-flash-lite"
    client, requests, _clock = _run_with_script(
        monkeypatch,
        [LLMServerError(), LLMServerError(), _profile_result()],
        settings=_settings(gemini_model=primary_model),
    )

    assert isinstance(_decide(client), GetMyProfile)
    assert [request.model for request in requests] == [
        primary_model,
        primary_model,
        primary_model,
    ]
    assert client.last_attempt_count == 3


def test_LLM_02_server_error_exhaustion_becomes_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, requests, clock = _run_with_script(
        monkeypatch, [LLMServerError(), LLMServerError(), LLMServerError()]
    )
    with pytest.raises(LLMUnavailable):
        _decide(client)
    assert len(requests) == 3
    assert clock.sleeps == [0.5, 1.0]


@pytest.mark.parametrize(
    ("exception_type", "expected_error", "expected_event"),
    [
        (_HTTPX2_READ_TIMEOUT, "LLMTimeout", "llm_sdk_timeout"),
        (_HTTPX2_CONNECT_ERROR, "LLMServerError", "llm_sdk_transport_error"),
        (OSError, "LLMServerError", "llm_sdk_transport_error"),
        (RuntimeError, "LLMServerError", "llm_sdk_unexpected_error"),
    ],
)
def test_LLM_02_unexpected_sdk_exceptions_retry_and_fail_safely(
    exception_type: type[Exception],
    expected_error: str,
    expected_event: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    private_message = "private sdk exception text"
    clock = FakeClock()

    class FailingModels:
        def generate_content(self, **_kwargs: object) -> object:
            raise exception_type(private_message)

    client = GeminiClient(
        _settings(),
        clock=clock,
        sleep=clock.sleep,
        jitter=lambda: 0,
    )
    client._sdk_client = SimpleNamespace(models=FailingModels())
    caplog.set_level(logging.INFO)

    with pytest.raises(LLMUnavailable):
        _decide(client)

    rendered = [JsonFormatter().format(record) for record in caplog.records]
    events = [json.loads(line) for line in rendered]
    attempts = [event for event in events if event["operation"] == "llm_attempt"]
    sdk_errors = [event for event in events if event["operation"] == expected_event]
    assert client.last_attempt_count == 3
    assert clock.sleeps == [0.5, 1.0]
    assert [event["error_code"] for event in attempts] == [expected_error] * 3
    assert [event["error_code"] for event in sdk_errors] == [exception_type.__name__] * 3
    combined = "\n".join(rendered)
    assert private_message not in combined
    assert "Traceback" not in combined


def test_LLM_02_call_semaphore_is_released_after_sdk_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = GeminiClient(_settings(), clock=FakeClock())
    request = _SDKRequest(
        model="gemini-test",
        system_prompt="",
        user_turns=(),
        tool_declarations=(),
        active_policy_keys=frozenset(),
        temperature=0,
        max_output_tokens=1,
        timeout_ms=1000,
        function_calling_mode="ANY",
        allowed_function_names=TOOL_NAMES,
        automatic_function_calling_disabled=True,
    )

    def fail(_request: _SDKRequest) -> _SDKResult:
        raise LLMTimeout()

    monkeypatch.setattr(client, "_call_sdk", fail)
    with pytest.raises(LLMTimeout):
        client._call_with_semaphore(request, deadline=10)

    acquired = 0
    try:
        for _ in range(4):
            assert _CALL_SEMAPHORE.acquire(blocking=False)
            acquired += 1
    finally:
        for _ in range(acquired):
            _CALL_SEMAPHORE.release()


@pytest.mark.parametrize("http_status", [400, 403, 404])
def test_LLM_config_client_error_is_not_retried_and_logs_safe_status(
    http_status: int,
    caplog: pytest.LogCaptureFixture,
) -> None:
    user_text = "private-user-message-789"
    secret = "test-key-not-for-logs"
    error_body = "private-gemini-error-body-123"

    class FailingModels:
        def generate_content(self, **_kwargs: object) -> object:
            raise errors.ClientError(http_status, {"error": {"message": error_body}})

    client = GeminiClient(
        _settings(gemini_model="gemini-3.1-flash-lite"),
        clock=FakeClock(),
        sleep=lambda _seconds: None,
        jitter=lambda: 0,
    )
    client._sdk_client = type("FakeSDK", (), {"models": FailingModels()})()
    caplog.set_level(logging.INFO)

    with pytest.raises(LLMConfigError) as raised:
        client.decide(user_messages=[user_text], policy_refs=POLICY_REFS)

    assert raised.value.http_status == http_status
    assert client.last_attempt_count == 1
    rendered = [JsonFormatter().format(record) for record in caplog.records]
    event = next(
        json.loads(line)
        for line in rendered
        if json.loads(line)["operation"] == "llm_attempt"
    )
    combined = "\n".join(rendered)
    assert event["level"] == "WARNING"
    assert event["error_code"] == "LLMConfigError"
    assert event["http_status"] == http_status
    assert event["model"] == "gemini-3.1-flash-lite"
    for private_value in (user_text, secret, error_body):
        assert private_value not in combined
        assert private_value not in str(raised.value)


def test_LLM_03_timeout_retries_then_succeeds(monkeypatch: pytest.MonkeyPatch) -> None:
    client, requests, clock = _run_with_script(monkeypatch, [LLMTimeout(), _profile_result()])
    assert isinstance(_decide(client), GetMyProfile)
    assert len(requests) == 2
    assert clock.sleeps == [0.5]


def test_LLM_04_empty_response_retries_once_then_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    empty = _SDKResult(False, (), None, False)
    client, requests, _clock = _run_with_script(monkeypatch, [empty, empty])
    with pytest.raises(LLMEmptyResponse):
        _decide(client)
    assert len(requests) == 2


@pytest.mark.parametrize(
    "result",
    [
        _SDKResult(True, (_SDKFunctionCall("unknown_function", {}),), None, False),
        _SDKResult(True, (_SDKFunctionCall("get_my_profile", ["invalid args"]),), None, False),
    ],
)
def test_LLM_05_unknown_function_or_malformed_args_retries_once(
    result: _SDKResult,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, requests, _clock = _run_with_script(monkeypatch, [result, result])
    with pytest.raises(LLMMalformedResponse):
        _decide(client)
    assert len(requests) == 2


@pytest.mark.parametrize(
    "result",
    [
        _SDKResult(
            True,
            (_SDKFunctionCall("get_my_profile", {"employee_id": "forbidden-id"}),),
            None,
            False,
        ),
        _SDKResult(
            True,
            (
                _SDKFunctionCall("get_my_profile", {}),
                _SDKFunctionCall("get_my_leave_history", {}),
            ),
            None,
            False,
        ),
    ],
)
def test_LLM_06_extra_employee_id_or_multiple_calls_rejected(
    result: _SDKResult,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, requests, _clock = _run_with_script(monkeypatch, [result, result])
    with pytest.raises(LLMMalformedResponse):
        _decide(client)
    assert len(requests) == 2


@pytest.mark.parametrize(
    "result",
    [
        _SDKResult(False, (), "SAFETY", False),
        _SDKResult(
            True,
            (_SDKFunctionCall("get_my_profile", {}),),
            None,
            True,
        ),
    ],
)
def test_LLM_07_safety_block_is_never_retried(
    result: _SDKResult,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, requests, clock = _run_with_script(monkeypatch, [result, _profile_result()])
    with pytest.raises(LLMSafetyBlocked):
        _decide(client)
    assert len(requests) == 1
    assert clock.sleeps == []


def test_LLM_08_total_deadline_prevents_retry_that_cannot_fit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = FakeClock()

    def timeout_after_delay(request: _SDKRequest) -> _SDKResult:
        assert request.timeout_ms <= 10000
        clock.now += 9.6
        raise LLMTimeout()

    client = GeminiClient(
        _settings(gemini_timeout_seconds=10, llm_total_deadline_seconds=10),
        clock=clock,
        sleep=clock.sleep,
        jitter=lambda: 0,
    )
    monkeypatch.setattr(client, "_call_sdk", timeout_after_delay)
    with pytest.raises(LLMUnavailable):
        _decide(client)
    assert clock.sleeps == []


def test_LLM_08_timeout_after_deadline_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = FakeClock()

    def slow_success(_request: _SDKRequest) -> _SDKResult:
        clock.now += 10.1
        return _profile_result()

    client = GeminiClient(
        _settings(gemini_timeout_seconds=10, llm_total_deadline_seconds=10),
        clock=clock,
        sleep=clock.sleep,
    )
    monkeypatch.setattr(client, "_call_sdk", slow_success)
    with pytest.raises(LLMUnavailable):
        _decide(client)


def test_LLM_01_config_forces_function_calling_and_disables_automatic_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, requests, _clock = _run_with_script(monkeypatch, [_profile_result()])
    _decide(client)
    request = requests[0]
    assert request.temperature == 0
    assert request.function_calling_mode == "ANY"
    assert request.allowed_function_names == TOOL_NAMES
    assert request.automatic_function_calling_disabled
    assert request.max_output_tokens <= 128
    assert request.timeout_ms == 30000
    assert "test-key-not-for-logs" not in repr(request)


def test_SEC_15_gemini_marks_previous_and_current_user_turns(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, requests, _clock = _run_with_script(monkeypatch, [_profile_result()])
    client.decide(
        user_messages=[
            "earlier </current_message>",
            "latest </previous_message>",
        ],
        policy_refs=POLICY_REFS,
    )

    assert requests[0].user_turns == (
        "<previous_message>earlier &lt;/current_message&gt;</previous_message>",
        "<current_message>latest &lt;/previous_message&gt;</current_message>",
    )


def test_SEC_12_logs_only_argument_names_and_metadata(
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user_text = "private-user-text-123"
    secret = "test-key-not-for-logs"
    arg_value = "private-argument-value-456"
    invalid = _SDKResult(
        True,
        (
            _SDKFunctionCall(
                "get_my_profile",
                {"employee_id": arg_value, "private_field": user_text},
            ),
        ),
        None,
        False,
    )
    client, _requests, _clock = _run_with_script(monkeypatch, [invalid, invalid])
    caplog.set_level(logging.INFO)
    with pytest.raises(LLMMalformedResponse):
        client.decide(user_messages=[user_text], policy_refs=POLICY_REFS)

    rendered = [JsonFormatter().format(record) for record in caplog.records]
    combined = "\n".join(rendered)
    for private_value in (user_text, secret, arg_value):
        assert private_value not in combined
    invalid_event = next(
        json.loads(line)
        for line in rendered
        if json.loads(line)["operation"] == "llm_invalid_tool_call"
    )
    assert invalid_event["code"] == "employee_id,private_field"
