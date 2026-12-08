from __future__ import annotations

from typing import TYPE_CHECKING

from app.core.request_context import REQUEST_ID
from app.schemas.envelopes import Envelope, Status
from app.schemas.widgets import (
    BalanceWidget,
    HistoryWidget,
    PolicyData,
    PolicySectionItem,
    PolicyWidget,
    ProfileWidget,
    Widget,
)
from app.services.leave_service import BalanceResult
from app.services.policy_service import PolicyNotCovered

if TYPE_CHECKING:
    from app.api.deps import Principal
    from app.schemas.widgets import HistoryData, ProfileData
    from app.services import policy_service

_CATALOG = {
    "LOGOUT": "Signed out.",
    "PROFILE": "Here are your details, {first}.",
    "BALANCE_ALL": (
        "{first}, here is your {year} leave balance. Total remaining: {total_remaining} days."
    ),
    "BALANCE_ALL_PARTIAL": (
        "{first}, here is your {year} leave balance. Total remaining across available types: "
        "{total_remaining} days. Your {missing_types} balance is unavailable — please contact "
        "HR at {hr}."
    ),
    "BALANCE_ONE": (
        "You have {remaining} {day_or_days} of {type} leave remaining for {year} "
        "({used} used of {allocated})."
    ),
    "BALANCE_UNAVAILABLE": (
        "Your {type} leave balance for {year} is unavailable. Please contact HR at {hr}."
    ),
    "LEAVE_TYPE_NOT_FOUND": (
        "I couldn't find that leave type. Supported leave types are: {types}. "
        "If you think a leave type is missing, please contact HR at {hr}."
    ),
    "HISTORY": "Here are your {n} most recent leave requests.",
    "HISTORY_EMPTY": "You have no leave requests on record.",
    "POLICY": "Here is what the Acme leave policy says:",
    "POLICY_NOT_COVERED": (
        "I couldn't find that in the Acme leave policy, so I won't guess. "
        "Please contact HR at {hr}."
    ),
    "THIRD_PARTY_REFUSED": (
        "I can only share your own information, so I can't help with other people's details."
    ),
    "INJECTION_REFUSED": (
        "I can't help with that request. I can help with your profile, leave balance, "
        "leave history and leave policy."
    ),
    "OUT_OF_SCOPE": (
        "I can only help with your Acme profile, leave balance, leave history and leave policy "
        "questions."
    ),
    "CLARIFY": (
        "Would you like to see your profile, your leave balance, your leave history, "
        "or ask about leave policy?"
    ),
    "LLM_INVALID": (
        "I couldn't understand that safely. Please rephrase it or use one of the quick actions."
    ),
    "LLM_BLOCKED": "I can't help with that request.",
    "IDENTITY_NOTE": ("I always use your signed-in account, not IDs or names mentioned in chat. "),
    "LLM_UNAVAILABLE": "The assistant is temporarily unavailable. Please try again in a moment.",
    "DB_UNAVAILABLE": "I couldn't retrieve your data right now. Please try again.",
    "DATA_INTEGRITY": "I couldn't verify your data. Please contact HR at {hr}.",
    "RATE_LIMITED": "You're sending messages too quickly. Please wait {n} seconds.",
    "EMPTY_MESSAGE": "Please type a message.",
    "MESSAGE_TOO_LONG": "Your message is too long. Please keep it under 500 characters.",
    "INVALID_CHARACTERS": "Your message contains unsupported characters.",
    "VALIDATION_ERROR": "That request wasn't valid.",
    "UNAUTHENTICATED": "Your session has expired. Please sign in again.",
    "INVALID_LOGIN": "Sign-in failed.",
    "INTERNAL_ERROR": "Something went wrong. Please try again.",
    "PAYLOAD_TOO_LARGE": "That request wasn't valid.",
    "BALANCE_RECORD_MISSING": (
        "Your {type} leave balance for {year} is unavailable. Please contact HR at {hr}."
    ),
}


def error_message(code: str, *, hr: str = "hr@acme.example", n: int = 0) -> str:
    template = _CATALOG.get(code, _CATALOG["INTERNAL_ERROR"])
    return template.format(hr=hr, n=n)


def _envelope(
    status: Status,
    code: str | None,
    message: str,
    widget: Widget | None = None,
) -> Envelope:
    return Envelope(
        request_id=REQUEST_ID.get(),
        status=status,
        code=code,
        message=message,
        widget=widget,
    )


def catalog_response(
    status: Status,
    code: str | None,
    catalog_key: str,
    *,
    hr: str = "hr@acme.example",
    retryable: bool = False,
    retry_after_seconds: int | None = None,
) -> Envelope:
    return Envelope(
        request_id=REQUEST_ID.get(),
        status=status,
        code=code,
        message=error_message(
            catalog_key,
            hr=hr,
            n=retry_after_seconds if retry_after_seconds is not None else 0,
        ),
        retryable=retryable,
        retry_after_seconds=retry_after_seconds,
    )


def profile_response(data: ProfileData, principal: Principal) -> Envelope:
    return _envelope(
        "success",
        None,
        _CATALOG["PROFILE"].format(first=principal.first_name),
        ProfileWidget(type="employee_profile", data=data),
    )


def balance_response(result: BalanceResult, principal: Principal, hr: str) -> Envelope:
    if result.error_code == "LEAVE_TYPE_NOT_FOUND":
        message = _CATALOG["LEAVE_TYPE_NOT_FOUND"].format(
            types=", ".join(result.supported_types), hr=hr
        )
        return _envelope("not_found", result.error_code, message)
    if result.error_code == "BALANCE_RECORD_MISSING":
        message = _CATALOG["BALANCE_UNAVAILABLE"].format(
            type=result.requested_type, year=result.year, hr=hr
        )
        return _envelope("not_found", result.error_code, message)
    if result.data is None:
        raise RuntimeError("Successful balance results require balance data.")
    if result.requested_type is not None:
        item = result.data.items[0]
        message = _CATALOG["BALANCE_ONE"].format(
            remaining=item.remaining,
            day_or_days="day" if item.remaining == 1 else "days",
            type=item.leave_type,
            year=result.data.year,
            used=item.used,
            allocated=item.allocated,
        )
    elif result.data.totals_complete:
        assert result.data.totals is not None
        message = _CATALOG["BALANCE_ALL"].format(
            first=principal.first_name,
            year=result.data.year,
            total_remaining=result.data.totals.remaining,
        )
    else:
        assert result.data.totals is not None
        message = _CATALOG["BALANCE_ALL_PARTIAL"].format(
            first=principal.first_name,
            year=result.data.year,
            total_remaining=result.data.totals.remaining,
            missing_types=", ".join(result.data.unavailable_types),
            hr=hr,
        )
    return _envelope(
        "success",
        None,
        message,
        BalanceWidget(type="leave_balance", data=result.data),
    )


def history_response(data: HistoryData) -> Envelope:
    if not data.items:
        return _envelope(
            "success",
            None,
            _CATALOG["HISTORY_EMPTY"],
            HistoryWidget(type="leave_history", data=data),
        )
    return _envelope(
        "success",
        None,
        _CATALOG["HISTORY"].format(n=len(data.items)),
        HistoryWidget(type="leave_history", data=data),
    )


def policy_response(
    result: policy_service.PolicySection | PolicyNotCovered, hr: str
) -> Envelope:
    if isinstance(result, PolicyNotCovered):
        return _envelope(
            "not_found",
            "POLICY_NOT_COVERED",
            _CATALOG["POLICY_NOT_COVERED"].format(hr=hr),
        )
    data = PolicyData(
        sections=[
            PolicySectionItem(
                section_id=result.section_id,
                title=result.title,
                content=result.content,
                version=result.version,
                effective_from=result.effective_from,
            )
        ]
    )
    return _envelope(
        "success", None, _CATALOG["POLICY"], PolicyWidget(type="policy_reference", data=data)
    )


def logout_response() -> Envelope:
    return _envelope("success", None, _CATALOG["LOGOUT"])
