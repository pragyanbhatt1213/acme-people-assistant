from __future__ import annotations

from typing import TYPE_CHECKING, Literal, Protocol

if TYPE_CHECKING:
    from app.schemas.llm import ToolCall

ModelPreference = Literal["primary", "alternate"]


class PolicyRef(Protocol):
    section_id: str
    title: str


class LLMClient(Protocol):
    def decide(
        self,
        *,
        user_messages: list[str],
        policy_refs: list[PolicyRef],
        model_preference: ModelPreference = "primary",
    ) -> ToolCall: ...


class LLMError(Exception):
    def __init__(self, message: str = "The language model request failed.") -> None:
        super().__init__(message)


class LLMTimeout(LLMError):
    def __init__(self) -> None:
        super().__init__("The language model request timed out.")


class LLMRateLimited(LLMError):
    def __init__(self, retry_after: float | None = None) -> None:
        self.retry_after = retry_after
        super().__init__("The language model is rate limited.")


class LLMServerError(LLMError):
    def __init__(self) -> None:
        super().__init__("The language model server failed.")


class LLMConfigError(LLMError):
    def __init__(self, http_status: int) -> None:
        self.http_status = http_status
        super().__init__("The language model request configuration was rejected.")


class LLMEmptyResponse(LLMError):
    def __init__(self) -> None:
        super().__init__("The language model returned no function call.")


class LLMMalformedResponse(LLMError):
    def __init__(self) -> None:
        super().__init__("The language model returned an invalid function call.")


class LLMSafetyBlocked(LLMError):
    def __init__(self) -> None:
        super().__init__("The language model blocked the request.")


class LLMUnavailable(LLMError):
    def __init__(self) -> None:
        super().__init__("The language model is unavailable.")
