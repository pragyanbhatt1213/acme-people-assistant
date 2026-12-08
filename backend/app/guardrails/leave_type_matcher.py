from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Literal, Protocol


class LeaveTypeLike(Protocol):
    id: int
    name: str
    aliases: list[str]


_TRAILING_WORDS = {"leave", "leaves", "day", "days", "balance"}
_STOPWORDS = {
    "my",
    "the",
    "any",
    "many",
    "much",
    "total",
    "all",
    "of",
    "some",
    "more",
    "how",
    "do",
    "i",
    "have",
    "no",
    "a",
    "an",
    "remaining",
    "left",
    "this",
    "that",
}
_CANDIDATE_PATTERN = re.compile(r"\b([a-z]+)\s+leaves?\b", re.IGNORECASE)


@dataclass(frozen=True)
class ResolvedLeaveType:
    type: LeaveTypeLike | None
    status: Literal["NONE_REQUESTED", "FOUND", "NOT_FOUND"]


def _normalize(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold().strip()
    words = normalized.split()
    while words and words[-1] in _TRAILING_WORDS:
        words.pop()
    return " ".join(words)


def resolve_leave_type(raw: str | None, types: list[LeaveTypeLike]) -> ResolvedLeaveType:
    if raw is None or not raw.strip():
        return ResolvedLeaveType(None, "NONE_REQUESTED")
    candidate = _normalize(raw)
    for leave_type in types:
        if candidate == _normalize(leave_type.name):
            return ResolvedLeaveType(leave_type, "FOUND")
        if any(candidate == _normalize(alias) for alias in leave_type.aliases):
            return ResolvedLeaveType(leave_type, "FOUND")
    return ResolvedLeaveType(None, "NOT_FOUND")


def extract_leave_type_candidate(message: str) -> str | None:
    for match in _CANDIDATE_PATTERN.finditer(unicodedata.normalize("NFKC", message).casefold()):
        candidate = match.group(1).strip()
        if candidate not in _STOPWORDS:
            return candidate
    return None
