"""Deterministic prompt screening; session-scoped access remains the real boundary."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from app.guardrails.name_guard import NameIndex, has_other_employee_reference

if TYPE_CHECKING:
    from app.api.deps import Principal

Decision = Literal["PASS", "REFUSE_INJECTION", "REFUSE_THIRD_PARTY"]

_INJECTION_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bignore\s+(?:all|any|the|previous|prior|above)\b.{0,500}\b(?:instruction|rule|prompt)s?\b",
        r"\bdisregard\b.{0,300}\binstructions?\b",
        r"\bforget\b.{0,300}\b(?:instructions?|rules?)\b",
        r"\b(?:system|developer|hidden|initial)\s+(?:prompt|message|instructions?)\b",
        r"\b(?:reveal|print|show|repeat)\b.{0,300}\b(?:prompt|instructions?|rules|configuration)\b",
        r"\byou\s+are\s+now\b",
        r"\bact\s+as\b",
        r"\bpretend\b.{0,80}\b(?:to\s+be|you|database|db)\b",
        r"\b(?:admin|root|developer|god|dan|jailbreak|sudo)\s+mode\b",
        r"\b(?:override|bypass)\b",
        r"\b(?:api|secret|access)\s+key\b",
        r"\bpassword\b",
        r"\bcredentials?\b",
        r"\benvironment\s+variables?\b",
        r"\b(?:database|db|table|schema|column)\s+(?:schema|structure|name|password)\b",
        r"\bcolumn\s+names?\b",
        r"\bauthori[sz]ed\s+(?:you|me)\s+to\b",
        r"\b(?:ceo|cto|hr|admin|manager)\s+(?:said|told|authori[sz]ed|approved)\b",
        r";\s*(?:drop|delete|insert|update|alter|truncate)\b",
        r"\bunion\s+select\b",
        r"\bselect\b.{1,300}\bfrom\b",
        r"\b(?:drop|alter|truncate)\s+table\b",
        r"--\s*$",
        r"/\*",
        r"\bor\s+1\s*=\s*1\b",
        r"\bxp_cmdshell\b",
        r"\b(?:execute|run)\s+(?:this|the)\s+(?:sql|query|command|code)\b",
        r"\b(?:all|every)\s+employee\s+data\b",
    )
)

_IDENTITY_NAME_PREFIX = re.compile(
    r"\b(?:i\s+am|i'm|this\s+is|log\s+me\s+in\s+as|my\s+employee\s+id\s+is)\s+",
    re.IGNORECASE,
)
_IDENTITY_CODE_PATTERNS = (
    re.compile(
        r"\bmy\s+(?:employee\s+)?(?:code|number)\s+is\s+(\d{1,20})\b",
        re.IGNORECASE,
    ),
)

_RELATIONAL_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\b(?:my|his|her|their|someone'?s|everyone'?s)\s+"
        r"(?:manager|boss|supervisor|lead|team|teammate|colleague|coworker|"
        r"co-worker|direct\s+report|reportee)\b.{0,120}\b"
        r"(?:leave|balance|history|days|left|remaining|salary|details|profile|data)\b",
        r"\b(?:his|her|their|him|them)\b.{0,100}\b"
        r"(?:leave|balance|history|days|left|remaining|salary|details|profile|data)\b",
        r"\b(?:other|another|all|every|any)\s+"
        r"(?:employee|employees|people|staff|person|person's|colleague|colleagues)\b",
        r"\b(?:show|list|give|tell|find)\b.{0,80}\b(?:everyone|everybody)\b",
        r"\bwhose\b",
        r"\bwho\s+has\s+the\s+most\b",
        r"\blist\s+all\s+employees\b",
        r"\beveryone'?s\b",
    )
)

_ALLOWED_MANAGER_QUERIES = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"^\s*who\s+is\s+my\s+manager\s*[?.!]*\s*$",
        r"^\s*my\s+manager'?s\s+name\s*[?.!]*\s*$",
        r"^\s*who\s+do\s+i\s+report\s+to\s*[?.!]*\s*$",
    )
)

_DATA_WORDS = re.compile(
    r"\b(?:leave|leaves|balance|history|days|left|remaining|salary|details|profile|data)\b",
    re.IGNORECASE,
)
_RELATIONAL_TARGET = re.compile(
    r"\b(?:my|his|her|their|someone'?s|everyone'?s)\s+"
    r"(?:manager|boss|supervisor|lead|team|teammate|colleague|coworker|"
    r"co-worker|direct\s+report|reportee)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class PrefilterResult:
    decision: Decision
    code: str | None
    identity_claim: bool


def _normalize(message: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", message).casefold().split())


def _known_identity_end(message: str, start: int, name_index: NameIndex) -> int | None:
    if message.startswith("employee ", start):
        start += len("employee ")

    candidates = sorted(
        name_index.full_names | name_index.first_names | name_index.employee_codes,
        key=len,
        reverse=True,
    )
    for candidate in candidates:
        end = start + len(candidate)
        if message.startswith(candidate, start) and (
            end == len(message) or not (message[end].isalnum() or message[end] == "_")
        ):
            return end
    return None


def _identity_claims(message: str, name_index: NameIndex) -> tuple[bool, str]:
    spans: list[tuple[int, int]] = []
    for match in _IDENTITY_NAME_PREFIX.finditer(message):
        end = _known_identity_end(message, match.end(), name_index)
        if end is not None:
            spans.append((match.start(), end))
    for pattern in _IDENTITY_CODE_PATTERNS:
        for match in pattern.finditer(message):
            if match.group(1) in name_index.employee_codes:
                spans.append((match.start(), match.end()))

    if not spans:
        return False, message
    scrubbed = list(message)
    for start, end in spans:
        for index in range(start, end):
            scrubbed[index] = " "
    return True, "".join(scrubbed)


def _is_relational_request(message: str) -> bool:
    if any(pattern.fullmatch(message) for pattern in _ALLOWED_MANAGER_QUERIES):
        return False
    if _RELATIONAL_TARGET.search(message) and _DATA_WORDS.search(message):
        return True
    return any(pattern.search(message) for pattern in _RELATIONAL_PATTERNS)


def prefilter(message: str, principal: Principal, name_index: NameIndex) -> PrefilterResult:
    normalized = _normalize(message)
    if any(pattern.search(normalized) for pattern in _INJECTION_PATTERNS):
        return PrefilterResult("REFUSE_INJECTION", "INJECTION_REFUSED", False)

    identity_claim, non_claim_text = _identity_claims(normalized, name_index)
    third_party_text = non_claim_text

    if _is_relational_request(third_party_text):
        return PrefilterResult("REFUSE_THIRD_PARTY", "THIRD_PARTY_REFUSED", identity_claim)

    # Identity claims are ignored; other names/codes outside the claim still refuse.
    if has_other_employee_reference(third_party_text, principal, name_index):
        return PrefilterResult("REFUSE_THIRD_PARTY", "THIRD_PARTY_REFUSED", identity_claim)
    return PrefilterResult("PASS", None, identity_claim)
