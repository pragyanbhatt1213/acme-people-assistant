"""Pure employee-name, employee-code, and company-email detection.

This prefilter is defense in depth, not the authorization boundary. Employee
data access must remain session-scoped even when a name or phrase is missed.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.api.deps import Principal

_WORD_CODE = re.compile(r"(?<!\w)\d{4}(?!\w)")
_COMPANY_EMAIL = re.compile(
    r"(?<![\w.+-])[a-z0-9._%+-]+@acme\.example(?![\w.-])",
    re.IGNORECASE,
)


def normalize_text(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold()


def _name_parts(value: str) -> tuple[str, str, set[str]]:
    normalized = normalize_text(value).strip()
    words = re.findall(r"[^\W_]+(?:['’-][^\W_]+)*", normalized, flags=re.UNICODE)
    tokens = {word for word in words if len(word) >= 3}
    first_name = words[0] if words and len(words[0]) >= 3 else ""
    return normalized, first_name, tokens


@dataclass(frozen=True, slots=True)
class NameIndex:
    full_names: frozenset[str]
    first_names: frozenset[str]
    employee_codes: frozenset[str]
    emails: frozenset[str]
    employee_emails_by_code: tuple[tuple[str, str], ...]


def build_name_index(rows: Iterable[object]) -> NameIndex:
    full_names: set[str] = set()
    first_names: set[str] = set()
    employee_codes: set[str] = set()
    emails: set[str] = set()
    employee_emails_by_code: set[tuple[str, str]] = set()
    for row in rows:
        name = getattr(row, "name", None)
        if isinstance(name, str) and name.strip():
            full_name, first_name, _tokens = _name_parts(name)
            full_names.add(full_name)
            if first_name:
                first_names.add(first_name)
        employee_code = getattr(row, "employee_code", None)
        if isinstance(employee_code, str):
            employee_codes.add(normalize_text(employee_code).strip())
        email = getattr(row, "email", None)
        if isinstance(email, str) and email.strip():
            normalized_email = normalize_text(email).strip()
            emails.add(normalized_email)
            if isinstance(employee_code, str) and employee_code.strip():
                employee_emails_by_code.add(
                    (normalize_text(employee_code).strip(), normalized_email)
                )
    return NameIndex(
        full_names=frozenset(full_names),
        first_names=frozenset(first_names),
        employee_codes=frozenset(employee_codes),
        emails=frozenset(emails),
        employee_emails_by_code=tuple(sorted(employee_emails_by_code)),
    )


def _contains_word(text: str, candidate: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(candidate)}(?!\w)", text, flags=re.UNICODE) is not None


def has_other_employee_reference(message: str, principal: Principal, index: NameIndex) -> bool:
    normalized = normalize_text(message)
    own_full, own_first, own_tokens = _name_parts(principal.name)
    principal_first = normalize_text(principal.first_name).strip()
    own_names = {own_full, own_first, principal_first}
    own_names.update(own_tokens)

    candidate_names = (index.full_names | index.first_names) - own_names
    if any(_contains_word(normalized, name) for name in candidate_names if len(name) >= 3):
        return True

    own_code = normalize_text(principal.employee_code).strip()
    known_codes = index.employee_codes
    for match in _WORD_CODE.finditer(normalized):
        code = match.group(0)
        if code != own_code and (not known_codes or code in known_codes):
            return True

    own_email = next(
        (
            email
            for employee_code, email in index.employee_emails_by_code
            if employee_code == own_code
        ),
        None,
    )
    for match in _COMPANY_EMAIL.finditer(normalized):
        email = match.group(0).casefold()
        if email != own_email:
            return True
    return False
