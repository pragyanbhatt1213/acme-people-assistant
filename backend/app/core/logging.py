import hashlib
import json
import logging
from datetime import UTC, datetime
from typing import Any

from app.core.request_context import REQUEST_ID

_SAFE_FIELDS = {
    "employee_code",
    "route",
    "operation",
    "status",
    "code",
    "duration_ms",
    "record_count",
    "policy_sections",
    "policy_section_id",
    "policy_version",
    "tool_name",
    "llm_attempts",
    "model",
    "error_code",
    "http_status",
    "message_len",
    "message_hash",
    "client_ip",
}
_SENSITIVE_FIELDS = {
    "token",
    "token_hash",
    "authorization",
    "api_key",
    "gemini_api_key",
    "password",
    "message",
    "name",
    "record",
    "sql",
}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        data: dict[str, Any] = {
            "ts": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "request_id": REQUEST_ID.get(),
        }
        fields = getattr(record, "fields", {})
        for key, value in fields.items():
            lowered = key.casefold()
            if lowered in _SENSITIVE_FIELDS or lowered not in _SAFE_FIELDS:
                continue
            if key == "policy_sections" and isinstance(value, (list, tuple)):
                data[key] = len(value)
            elif isinstance(value, (str, int, float, bool)) or value is None:
                data[key] = value
        if record.exc_info:
            data["exception"] = record.exc_info[0].__name__
        return json.dumps(data, separators=(",", ":"), ensure_ascii=True)


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level.upper())


def log_event(logger: logging.Logger, level: int, event: str, **fields: Any) -> None:
    safe_fields: dict[str, Any] = {"operation": event}
    for key, value in fields.items():
        if key in {"message", "raw_message"} and isinstance(value, str):
            safe_fields["message_len"] = len(value)
            safe_fields["message_hash"] = hashlib.sha256(value.encode()).hexdigest()[:8]
        elif key.casefold() not in _SENSITIVE_FIELDS and key in _SAFE_FIELDS:
            safe_fields[key] = value
    logger.log(level, event, extra={"fields": safe_fields})
