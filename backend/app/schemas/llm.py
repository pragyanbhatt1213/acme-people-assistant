from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Annotated, Literal, TypeAlias

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, field_validator

from app.llm.client import LLMMalformedResponse

_SQL_ARGUMENT_PATTERN = re.compile(
    r";|--|/\*|\*/|\b(?:select|insert|update|delete|drop|alter|truncate|union)\b",
    re.IGNORECASE,
)


class ToolModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class GetMyProfile(ToolModel):
    name: Literal["get_my_profile"]


class GetMyLeaveBalance(ToolModel):
    name: Literal["get_my_leave_balance"]
    leave_type: str | None = Field(default=None, max_length=40)

    @field_validator("leave_type")
    @classmethod
    def reject_sql_shapes(cls, value: str | None) -> str | None:
        if value is not None and _SQL_ARGUMENT_PATTERN.search(value):
            raise ValueError("Invalid leave type.")
        return value


class GetMyLeaveHistory(ToolModel):
    name: Literal["get_my_leave_history"]


class LookupLeavePolicy(ToolModel):
    name: Literal["lookup_leave_policy"]
    section_id: str = Field(min_length=1)


class RefuseThirdPartyRequest(ToolModel):
    name: Literal["refuse_third_party_request"]


class DeclineOutOfScope(ToolModel):
    name: Literal["decline_out_of_scope"]


class RequestClarification(ToolModel):
    name: Literal["request_clarification"]


ToolCall: TypeAlias = Annotated[
    GetMyProfile
    | GetMyLeaveBalance
    | GetMyLeaveHistory
    | LookupLeavePolicy
    | RefuseThirdPartyRequest
    | DeclineOutOfScope
    | RequestClarification,
    Field(discriminator="name"),
]

_TOOL_CALL_ADAPTER = TypeAdapter(ToolCall)


def parse_tool_call(
    name: str,
    args: Mapping[str, object],
    allowed_policy_keys: set[str] | frozenset[str] | list[str] | tuple[str, ...],
) -> ToolCall:
    if (
        not isinstance(name, str)
        or not isinstance(args, Mapping)
        or any(not isinstance(key, str) for key in args)
        or "name" in args
    ):
        raise LLMMalformedResponse() from None
    try:
        parsed = _TOOL_CALL_ADAPTER.validate_python({"name": name, **args})
    except ValidationError:
        raise LLMMalformedResponse() from None
    if isinstance(parsed, LookupLeavePolicy):
        allowed = set(allowed_policy_keys) | {"NONE"}
        if parsed.section_id not in allowed:
            raise LLMMalformedResponse() from None
    return parsed
