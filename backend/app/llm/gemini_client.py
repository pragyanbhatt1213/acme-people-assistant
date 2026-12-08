from __future__ import annotations

import logging
import math
import random
import re
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any

from app.core.config import Settings
from app.core.logging import log_event
from app.llm.client import (
    LLMClient,
    LLMConfigError,
    LLMEmptyResponse,
    LLMError,
    LLMMalformedResponse,
    LLMRateLimited,
    LLMSafetyBlocked,
    LLMServerError,
    LLMTimeout,
    LLMUnavailable,
    ModelPreference,
    PolicyRef,
)
from app.llm.prompts import build_system_prompt, wrap_user_message
from app.llm.tools import TOOL_NAMES, build_tool_declarations
from app.schemas.llm import ToolCall, parse_tool_call

_LOGGER = logging.getLogger(__name__)
_CALL_SEMAPHORE = threading.BoundedSemaphore(4)
_ARGUMENT_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}\Z")
_MAX_OUTPUT_TOKENS = 128
_ALTERNATE_MODELS = {
    "gemini-3.1-flash-lite": "gemini-3.5-flash-lite",
    "gemini-3.5-flash-lite": "gemini-3.1-flash-lite",
}
_DEFAULT_ALTERNATE_MODEL = "gemini-3.5-flash-lite"


@dataclass(frozen=True, slots=True)
class _SDKRequest:
    model: str
    system_prompt: str
    user_turns: tuple[str, ...]
    tool_declarations: tuple[dict[str, Any], ...]
    active_policy_keys: frozenset[str]
    temperature: float
    max_output_tokens: int
    timeout_ms: int
    function_calling_mode: str
    allowed_function_names: tuple[str, ...]
    automatic_function_calling_disabled: bool


@dataclass(frozen=True, slots=True)
class _SDKFunctionCall:
    name: str | None
    args: object


@dataclass(frozen=True, slots=True)
class _SDKResult:
    has_candidates: bool
    function_calls: tuple[_SDKFunctionCall, ...]
    prompt_block_reason: str | None
    safety_finish: bool


class GeminiClient(LLMClient):
    def __init__(
        self,
        settings: Settings,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        jitter: Callable[[], float] | None = None,
    ) -> None:
        from google import genai

        api_key = settings.gemini_api_key
        if api_key is None:
            raise ValueError("GEMINI_API_KEY is required to construct GeminiClient.")
        self._settings = settings
        self._clock = clock
        self._sleep = sleep
        self._jitter = jitter or (lambda: random.uniform(0.0, 0.25))
        self._attempts = threading.local()
        self._sdk_client = genai.Client(api_key=api_key.get_secret_value())

    @property
    def last_attempt_count(self) -> int:
        return getattr(self._attempts, "count", 0)

    def decide(
        self,
        *,
        user_messages: list[str],
        policy_refs: list[PolicyRef],
        model_preference: ModelPreference = "primary",
    ) -> ToolCall:
        if not user_messages:
            raise LLMEmptyResponse()

        self._attempts.count = 0
        started = self._clock()
        deadline = started + self._settings.llm_total_deadline_seconds
        model = self._model_for_preference(model_preference)
        transient_retries = 0
        invalid_retries = 0
        attempt = 0
        active_section_id_order = tuple(dict.fromkeys(ref.section_id for ref in policy_refs))
        active_policy_keys = frozenset(active_section_id_order)

        while True:
            remaining = deadline - self._clock()
            if remaining <= 0:
                raise LLMUnavailable()

            request = _SDKRequest(
                model=model,
                system_prompt=build_system_prompt(policy_refs),
                user_turns=tuple(
                    wrap_user_message(
                        message,
                        tag=(
                            "current_message"
                            if index == len(user_messages) - 1
                            else "previous_message"
                        ),
                    )
                    for index, message in enumerate(user_messages)
                ),
                tool_declarations=tuple(build_tool_declarations(active_section_id_order)),
                active_policy_keys=active_policy_keys,
                temperature=self._settings.llm_temperature,
                max_output_tokens=_MAX_OUTPUT_TOKENS,
                timeout_ms=max(
                    1,
                    int(min(self._settings.gemini_timeout_seconds, remaining) * 1000),
                ),
                function_calling_mode="ANY",
                allowed_function_names=TOOL_NAMES,
                automatic_function_calling_disabled=True,
            )
            attempt += 1
            self._attempts.count = attempt
            attempt_started = self._clock()
            try:
                result = self._call_with_semaphore(request, deadline)
                if self._clock() >= deadline:
                    raise LLMUnavailable()
                if result.prompt_block_reason or result.safety_finish:
                    self._log_attempt(
                        attempt,
                        attempt_started,
                        "LLMSafetyBlocked",
                        model=request.model,
                    )
                    raise LLMSafetyBlocked()
                if not result.has_candidates or not result.function_calls:
                    raise LLMEmptyResponse()
                if len(result.function_calls) != 1:
                    self._log_invalid_tool_call(result.function_calls)
                    raise LLMMalformedResponse()

                call = result.function_calls[0]
                if not isinstance(call.args, Mapping):
                    self._log_invalid_tool_call(result.function_calls)
                    raise LLMMalformedResponse()
                try:
                    parsed = parse_tool_call(
                        call.name or "",
                        call.args,
                        active_policy_keys,
                    )
                except LLMMalformedResponse:
                    self._log_invalid_tool_call(result.function_calls)
                    raise
                self._log_attempt(attempt, attempt_started, None, model=request.model)
                return parsed
            except LLMSafetyBlocked:
                raise
            except (LLMEmptyResponse, LLMMalformedResponse) as error:
                self._log_attempt(
                    attempt,
                    attempt_started,
                    type(error).__name__,
                    model=request.model,
                )
                if invalid_retries >= 1:
                    raise
                invalid_retries += 1
            except (LLMTimeout, LLMRateLimited, LLMServerError) as error:
                self._log_attempt(
                    attempt,
                    attempt_started,
                    type(error).__name__,
                    model=request.model,
                )
                if transient_retries >= self._settings.llm_max_retries:
                    raise LLMUnavailable() from None
                remaining = deadline - self._clock()
                delay = self._retry_delay(error, transient_retries)
                if delay >= remaining:
                    raise LLMUnavailable() from None
                transient_retries += 1
                self._sleep(delay)
            except LLMConfigError as error:
                self._log_attempt(
                    attempt,
                    attempt_started,
                    type(error).__name__,
                    model=request.model,
                    http_status=error.http_status,
                )
                raise
            except LLMError as error:
                self._log_attempt(
                    attempt,
                    attempt_started,
                    type(error).__name__,
                    model=request.model,
                )
                raise

    def _call_with_semaphore(self, request: _SDKRequest, deadline: float) -> _SDKResult:
        remaining = deadline - self._clock()
        if remaining <= 0 or not _CALL_SEMAPHORE.acquire(timeout=min(2.0, remaining)):
            raise LLMUnavailable()
        try:
            remaining = deadline - self._clock()
            if remaining < 0.001:
                raise LLMUnavailable()
            bounded_request = replace(
                request,
                timeout_ms=min(request.timeout_ms, int(remaining * 1000)),
            )
            return self._call_sdk(bounded_request)
        finally:
            _CALL_SEMAPHORE.release()

    def _call_sdk(self, request: _SDKRequest) -> _SDKResult:
        import httpx
        from google.genai import errors, types
        from google.genai._interactions_errors import APIConnectionError, APITimeoutError

        sdk_tools = [
            types.Tool.model_validate({"function_declarations": list(request.tool_declarations)})
        ]
        config = types.GenerateContentConfig(
            system_instruction=request.system_prompt,
            temperature=request.temperature,
            max_output_tokens=request.max_output_tokens,
            tools=sdk_tools,
            tool_config=types.ToolConfig(
                function_calling_config=types.FunctionCallingConfig(
                    mode=types.FunctionCallingConfigMode.ANY,
                    allowed_function_names=list(request.allowed_function_names),
                )
            ),
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            automatic_continuation=False,
            http_options=types.HttpOptions(
                timeout=request.timeout_ms,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
        contents = [
            types.Content(role="user", parts=[types.Part(text=turn)]) for turn in request.user_turns
        ]
        try:
            response = self._sdk_client.models.generate_content(
                model=request.model,
                contents=contents,
                config=config,
            )
        except LLMError:
            raise
        except (httpx.TimeoutException, TimeoutError, APITimeoutError):
            raise LLMTimeout() from None
        except errors.ClientError as error:
            if error.code == 429:
                raise LLMRateLimited(self._retry_after(error)) from None
            if error.code in {400, 403, 404}:
                raise LLMConfigError(error.code) from None
            raise LLMError() from None
        except errors.ServerError:
            raise LLMServerError() from None
        except APIConnectionError:
            raise LLMServerError() from None
        except errors.APIError:
            raise LLMServerError() from None
        except Exception as error:
            error_class = type(error).__name__
            module_name = type(error).__module__.split(".", maxsplit=1)[0].casefold()
            is_timeout = "timeout" in error_class.casefold() or isinstance(error, TimeoutError)
            is_transport = module_name in {"httpx", "httpx2", "httpcore", "ssl"} or isinstance(
                error, (OSError, ConnectionError)
            )
            if is_timeout:
                mapped_error: LLMError = LLMTimeout()
                event = "llm_sdk_timeout"
            elif is_transport:
                mapped_error = LLMServerError()
                event = "llm_sdk_transport_error"
            else:
                mapped_error = LLMServerError()
                event = "llm_sdk_unexpected_error"
            log_event(
                _LOGGER,
                logging.WARNING,
                event,
                error_code=error_class,
            )
            raise mapped_error from None

        candidates = response.candidates or []
        calls: list[_SDKFunctionCall] = []
        safety_finish = False
        for candidate in candidates:
            finish_reason = self._enum_name(candidate.finish_reason)
            safety_finish = safety_finish or finish_reason == "SAFETY"
            content = candidate.content
            for part in content.parts if content and content.parts else []:
                function_call = part.function_call
                if function_call is not None:
                    calls.append(
                        _SDKFunctionCall(
                            function_call.name,
                            function_call.args if function_call.args is not None else {},
                        )
                    )

        block_reason = self._enum_name(
            response.prompt_feedback.block_reason if response.prompt_feedback else None
        )
        if block_reason in {"", "BLOCKED_REASON_UNSPECIFIED", "UNSPECIFIED"}:
            block_reason = None
        return _SDKResult(bool(candidates), tuple(calls), block_reason, safety_finish)

    @staticmethod
    def _enum_name(value: object) -> str:
        name = getattr(value, "name", None)
        return str(name if name is not None else value or "").upper()

    @staticmethod
    def _retry_after(error: Exception) -> float | None:
        response = getattr(error, "response", None)
        headers = getattr(response, "headers", None)
        if headers is None:
            return None
        value = headers.get("retry-after")
        if value is not None:
            try:
                seconds = float(value)
                if math.isfinite(seconds) and seconds >= 0:
                    return seconds
            except (TypeError, ValueError):
                try:
                    retry_date = parsedate_to_datetime(value)
                    if retry_date.tzinfo is None:
                        retry_date = retry_date.replace(tzinfo=UTC)
                    return max(0.0, (retry_date - datetime.now(UTC)).total_seconds())
                except (TypeError, ValueError, OverflowError):
                    pass
        milliseconds = headers.get("retry-after-ms")
        if milliseconds is not None:
            try:
                value_ms = float(milliseconds)
                if math.isfinite(value_ms) and value_ms >= 0:
                    return value_ms / 1000
            except (TypeError, ValueError):
                pass
        return None

    def _retry_delay(self, error: Exception, retry_index: int) -> float:
        if isinstance(error, LLMRateLimited) and error.retry_after is not None:
            return error.retry_after
        return 0.5 * (2**retry_index) + min(0.25, max(0.0, self._jitter()))

    def _model_for_preference(self, preference: ModelPreference) -> str:
        primary = self._settings.gemini_model
        if preference == "primary":
            return primary
        return _ALTERNATE_MODELS.get(primary, _DEFAULT_ALTERNATE_MODEL)

    def _log_attempt(
        self,
        attempt: int,
        started: float,
        error: str | None,
        *,
        model: str,
        http_status: int | None = None,
    ) -> None:
        fields: dict[str, object] = {
            "code": f"attempt:{attempt}",
            "status": "error" if error else "success",
            "duration_ms": max(0, int((self._clock() - started) * 1000)),
            "error_code": error or "none",
            "model": model,
        }
        if http_status is not None:
            fields["http_status"] = http_status
        log_event(
            _LOGGER,
            logging.WARNING if error else logging.INFO,
            "llm_attempt",
            **fields,
        )

    @staticmethod
    def _log_invalid_tool_call(calls: tuple[_SDKFunctionCall, ...]) -> None:
        names = {
            key if _ARGUMENT_NAME.fullmatch(key) else "invalid_name"
            for call in calls
            if isinstance(call.args, Mapping)
            for key in call.args
            if isinstance(key, str)
        }
        rendered_names = ",".join(sorted(names)[:12]) or "none"
        log_event(
            _LOGGER,
            logging.WARNING,
            "llm_invalid_tool_call",
            code=rendered_names,
            error_code="LLMMalformedResponse",
        )
