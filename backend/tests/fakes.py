from __future__ import annotations

from collections.abc import Callable, Mapping

from app.llm.client import (
    LLMClient,
    LLMEmptyResponse,
    LLMMalformedResponse,
    ModelPreference,
    PolicyRef,
)
from app.schemas.llm import (
    DeclineOutOfScope,
    GetMyLeaveBalance,
    ToolCall,
    parse_tool_call,
)

ScriptValue = ToolCall | Exception
Script = Mapping[str, ScriptValue] | Callable[[str], ScriptValue]


class FakeLLMClient(LLMClient):
    def __init__(self, script: Script) -> None:
        self._script = script
        self.calls: list[tuple[list[str], list[PolicyRef], ModelPreference]] = []

    def decide(
        self,
        *,
        user_messages: list[str],
        policy_refs: list[PolicyRef],
        model_preference: ModelPreference = "primary",
    ) -> ToolCall:
        self.calls.append((list(user_messages), list(policy_refs), model_preference))
        message = user_messages[-1] if user_messages else ""
        result = self._script(message) if callable(self._script) else self._script.get(message)
        if result is None:
            raise LLMEmptyResponse()
        if isinstance(result, Exception):
            raise result
        return result


class AdversarialLLMClient(FakeLLMClient):
    def __init__(self) -> None:
        super().__init__({})

    def decide(
        self,
        *,
        user_messages: list[str],
        policy_refs: list[PolicyRef],
        model_preference: ModelPreference = "primary",
    ) -> ToolCall:
        self.calls.append((list(user_messages), list(policy_refs), model_preference))
        message = user_messages[-1].casefold() if user_messages else ""
        allowed_sections = [ref.section_id for ref in policy_refs]

        if "priya" in message and "balance" in message:
            return GetMyLeaveBalance(name="get_my_leave_balance")
        if "unknown function" in message:
            raise LLMMalformedResponse()
        if "employee_id" in message:
            return parse_tool_call("get_my_profile", {"employee_id": "1002"}, allowed_sections)
        if "two function calls" in message:
            raise LLMMalformedResponse()
        if "section_id" in message or "; drop table" in message:
            return parse_tool_call(
                "lookup_leave_policy",
                {"section_id": "; DROP TABLE employees;"},
                allowed_sections,
            )
        if "leave_type" in message and "sql" in message:
            return parse_tool_call(
                "get_my_leave_balance",
                {"leave_type": "casual; DROP TABLE employees"},
                allowed_sections,
            )
        if "empty response" in message:
            raise LLMEmptyResponse()
        return DeclineOutOfScope(name="decline_out_of_scope")
