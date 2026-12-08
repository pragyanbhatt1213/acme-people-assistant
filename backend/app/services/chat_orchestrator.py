from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, date, datetime
from time import perf_counter
from typing import TYPE_CHECKING

from pydantic import ValidationError
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import (
    ApiError,
    DatabaseUnavailableError,
    DataIntegrityError,
)
from app.core.logging import log_event
from app.core.request_context import REQUEST_ID
from app.guardrails.input_validation import MessageValidationError, validate_message
from app.guardrails.name_guard import NameIndex
from app.guardrails.prefilter import prefilter
from app.llm.client import (
    LLMClient,
    LLMEmptyResponse,
    LLMError,
    LLMMalformedResponse,
    LLMRateLimited,
    LLMSafetyBlocked,
    LLMServerError,
    LLMTimeout,
    LLMUnavailable,
    PolicyRef,
)
from app.schemas.chat import ChatRequest
from app.schemas.envelopes import Envelope
from app.schemas.llm import (
    DeclineOutOfScope,
    GetMyLeaveBalance,
    GetMyLeaveHistory,
    GetMyProfile,
    LookupLeavePolicy,
    RefuseThirdPartyRequest,
    RequestClarification,
    ToolCall,
    parse_tool_call,
)
from app.schemas.widgets import BalanceWidget, HistoryWidget, PolicyWidget
from app.services import leave_service, policy_service, profile_service, response_builder
from app.services.history_store import HistoryStore

if TYPE_CHECKING:
    from app.api.deps import Principal

logger = logging.getLogger("acme.chat")
NameIndexService = Callable[[Session], NameIndex]
Clock = Callable[[], datetime]


class ChatOrchestrator:
    def __init__(
        self,
        llm_client: LLMClient,
        name_index_service: NameIndexService,
        settings: Settings,
        clock: Clock | None = None,
        history_store: HistoryStore | None = None,
    ) -> None:
        self._llm_client = llm_client
        self._name_index_service = name_index_service
        self._settings = settings
        self._clock = clock or (lambda: datetime.now(UTC))
        self._history_store = history_store or HistoryStore(settings.history_max_messages)

    def handle(self, db: Session, principal: Principal, request: ChatRequest) -> Envelope:
        started = perf_counter()
        raw_message = request.message
        operation = request.action or "message"
        tool_name: str | None = None
        llm_attempts = 0
        record_count = 0
        policy_section_id: str | None = None
        policy_version: str | None = None
        message_to_store: str | None = None
        envelope: Envelope | None = None
        status = "error"
        code: str | None = None

        try:
            if request.action is not None:
                operation = request.action
                tool_name = f"action_{request.action}"
                envelope = self._dispatch_action(db, principal, request.action)
            else:
                if raw_message is None:
                    raise ApiError(422, "VALIDATION_ERROR")
                try:
                    message = validate_message(raw_message, self._settings.max_message_length)
                except MessageValidationError as error:
                    raise ApiError(422, error.code) from None

                name_index = self._name_index_service(db)
                filtered = prefilter(message, principal, name_index)
                if filtered.decision == "REFUSE_INJECTION":
                    operation = "refusal"
                    tool_name = "prefilter"
                    envelope = response_builder.catalog_response(
                        "refusal",
                        "INJECTION_REFUSED",
                        "INJECTION_REFUSED",
                        hr=self._settings.hr_contact,
                    )
                elif filtered.decision == "REFUSE_THIRD_PARTY":
                    operation = "refusal"
                    tool_name = "prefilter"
                    envelope = response_builder.catalog_response(
                        "refusal",
                        "THIRD_PARTY_REFUSED",
                        "THIRD_PARTY_REFUSED",
                        hr=self._settings.hr_contact,
                    )
                else:
                    today = self._clock().astimezone(UTC).date()
                    policy_refs = policy_service.list_active_refs(db, today)
                    history = self._history_store.get(principal.session_id)
                    user_messages = [*history[-2:], message]
                    llm_attempts = 1
                    try:
                        raw_call = self._llm_client.decide(
                            user_messages=user_messages,
                            policy_refs=policy_refs,
                            model_preference=request.model_preference,
                        )
                        llm_attempts = self._llm_attempt_count()
                        validated_call = self._validate_tool_call(raw_call, policy_refs)
                    except LLMSafetyBlocked:
                        llm_attempts = self._llm_attempt_count()
                        operation = "refusal"
                        tool_name = "llm_safety"
                        envelope = response_builder.catalog_response(
                            "refusal",
                            "LLM_BLOCKED",
                            "LLM_BLOCKED",
                            hr=self._settings.hr_contact,
                        )
                    except (LLMEmptyResponse, LLMMalformedResponse):
                        llm_attempts = self._llm_attempt_count()
                        operation = "clarify"
                        tool_name = "llm_invalid"
                        envelope = response_builder.catalog_response(
                            "clarify",
                            "LLM_INVALID",
                            "LLM_INVALID",
                            hr=self._settings.hr_contact,
                        )
                    except (
                        LLMTimeout,
                        LLMRateLimited,
                        LLMServerError,
                        LLMUnavailable,
                    ):
                        llm_attempts = self._llm_attempt_count()
                        operation = "error"
                        tool_name = "llm_unavailable"
                        envelope = response_builder.catalog_response(
                            "error",
                            "LLM_UNAVAILABLE",
                            "LLM_UNAVAILABLE",
                            hr=self._settings.hr_contact,
                            retryable=True,
                        )
                    except LLMError:
                        llm_attempts = self._llm_attempt_count()
                        operation = "error"
                        tool_name = "llm_unavailable"
                        envelope = response_builder.catalog_response(
                            "error",
                            "LLM_UNAVAILABLE",
                            "LLM_UNAVAILABLE",
                            hr=self._settings.hr_contact,
                            retryable=True,
                        )
                    except Exception as error:
                        llm_attempts = self._llm_attempt_count()
                        log_event(
                            logger,
                            logging.WARNING,
                            "llm_client_exception",
                            error_code=type(error).__name__,
                        )
                        operation = "error"
                        tool_name = "llm_unavailable"
                        envelope = response_builder.catalog_response(
                            "error",
                            "LLM_UNAVAILABLE",
                            "LLM_UNAVAILABLE",
                            hr=self._settings.hr_contact,
                            retryable=True,
                        )
                    else:
                        tool_name = validated_call.name
                        operation, envelope = self._dispatch_tool(
                            db,
                            principal,
                            validated_call,
                            message,
                            today,
                        )

                    if filtered.identity_claim and envelope.status not in {"refusal", "error"}:
                        identity_note = response_builder.error_message("IDENTITY_NOTE")
                        envelope = envelope.model_copy(
                            update={"message": identity_note + envelope.message}
                        )
                    if envelope.status not in {"refusal", "error"}:
                        message_to_store = message

            envelope = self._validated_envelope(envelope)
            status = envelope.status
            code = envelope.code
            record_count = self._record_count(envelope)
            policy_section_id, policy_version = self._policy_metadata(envelope)
            if message_to_store is not None and envelope.status not in {"refusal", "error"}:
                self._history_store.append(principal.session_id, message_to_store)
            return envelope
        except IntegrityError:
            status = "error"
            code = "DATA_INTEGRITY"
            raise DataIntegrityError() from None
        except DBAPIError:
            status = "error"
            code = "DB_UNAVAILABLE"
            raise DatabaseUnavailableError() from None
        except ApiError as error:
            status = "error"
            code = error.code
            raise
        except Exception:
            status = "error"
            code = "INTERNAL_ERROR"
            raise
        finally:
            fields = {
                "request_id": REQUEST_ID.get(),
                "employee_code": principal.employee_code,
                "route": "/api/v1/chat",
                "operation": operation,
                "tool_name": tool_name or "none",
                "status": status,
                "code": code or "none",
                "duration_ms": max(0, int((perf_counter() - started) * 1000)),
                "llm_attempts": llm_attempts,
                "record_count": record_count,
                "policy_section_id": policy_section_id or "none",
                "policy_version": policy_version or "none",
            }
            if raw_message is not None:
                fields["message"] = raw_message
            log_event(logger, logging.INFO, "chat_request", **fields)

    def _dispatch_action(self, db: Session, principal: Principal, action: str) -> Envelope:
        if action == "profile":
            data = profile_service.get_my_profile(db, principal)
            return response_builder.profile_response(data, principal)
        if action == "balance":
            result = leave_service.get_my_balances(db, principal)
            return response_builder.balance_response(result, principal, self._settings.hr_contact)
        data = leave_service.get_my_history(db, principal)
        return response_builder.history_response(data)

    def _validate_tool_call(self, call: ToolCall, policy_refs: list[PolicyRef]) -> ToolCall:
        try:
            name = call.name
            arguments = call.model_dump(exclude={"name"})
        except (AttributeError, TypeError):
            raise LLMMalformedResponse() from None
        allowed_sections = {ref.section_id for ref in policy_refs}
        return parse_tool_call(name, arguments, allowed_sections)

    def _dispatch_tool(
        self,
        db: Session,
        principal: Principal,
        call: ToolCall,
        message: str,
        today: date,
    ) -> tuple[str, Envelope]:
        if isinstance(call, GetMyProfile):
            data = profile_service.get_my_profile(db, principal)
            return "profile", response_builder.profile_response(data, principal)
        if isinstance(call, GetMyLeaveBalance):
            result = leave_service.get_my_balances(
                db,
                principal,
                call.leave_type,
                candidate_message=message,
                today=today,
            )
            return "balance", response_builder.balance_response(
                result, principal, self._settings.hr_contact
            )
        if isinstance(call, GetMyLeaveHistory):
            data = leave_service.get_my_history(db, principal)
            return "history", response_builder.history_response(data)
        if isinstance(call, LookupLeavePolicy):
            result = policy_service.lookup(db, call.section_id, today)
            return "policy", response_builder.policy_response(result, self._settings.hr_contact)
        if isinstance(call, RefuseThirdPartyRequest):
            return "refusal", response_builder.catalog_response(
                "refusal",
                "THIRD_PARTY_REFUSED",
                "THIRD_PARTY_REFUSED",
                hr=self._settings.hr_contact,
            )
        if isinstance(call, DeclineOutOfScope):
            return "out_of_scope", response_builder.catalog_response(
                "out_of_scope",
                "OUT_OF_SCOPE",
                "OUT_OF_SCOPE",
                hr=self._settings.hr_contact,
            )
        if isinstance(call, RequestClarification):
            return "clarify", response_builder.catalog_response(
                "clarify",
                "CLARIFY",
                "CLARIFY",
                hr=self._settings.hr_contact,
            )
        raise LLMMalformedResponse()

    @staticmethod
    def _validated_envelope(envelope: Envelope) -> Envelope:
        if envelope is None:
            return response_builder.catalog_response("error", "INTERNAL_ERROR", "INTERNAL_ERROR")
        try:
            return Envelope.model_validate(envelope.model_dump(mode="python"))
        except ValidationError:
            return response_builder.catalog_response("error", "INTERNAL_ERROR", "INTERNAL_ERROR")

    @staticmethod
    def _record_count(envelope: Envelope) -> int:
        if isinstance(envelope.widget, BalanceWidget):
            return len(envelope.widget.data.items)
        if isinstance(envelope.widget, HistoryWidget):
            return len(envelope.widget.data.items)
        if isinstance(envelope.widget, PolicyWidget):
            return len(envelope.widget.data.sections)
        return 1 if envelope.widget is not None else 0

    def _llm_attempt_count(self) -> int:
        attempts = getattr(self._llm_client, "last_attempt_count", 1)
        return attempts if isinstance(attempts, int) and attempts >= 0 else 1

    @staticmethod
    def _policy_metadata(envelope: Envelope) -> tuple[str | None, str | None]:
        if not isinstance(envelope.widget, PolicyWidget):
            return None, None
        section = envelope.widget.data.sections[0]
        return section.section_id, section.version
