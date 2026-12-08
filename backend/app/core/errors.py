import logging
from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import log_event
from app.core.request_context import REQUEST_ID
from app.schemas.envelopes import Envelope

logger = logging.getLogger("acme.errors")


class ApiError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        *,
        retryable: bool = False,
        retry_after_seconds: int | None = None,
    ) -> None:
        self.status_code = status_code
        self.code = code
        self.retryable = retryable
        self.retry_after_seconds = retry_after_seconds
        super().__init__(code)


class AuthenticationError(ApiError):
    def __init__(self, code: str = "UNAUTHENTICATED") -> None:
        super().__init__(401, code)


class DataIntegrityError(ApiError):
    def __init__(self) -> None:
        super().__init__(500, "DATA_INTEGRITY")


class DatabaseUnavailableError(ApiError):
    def __init__(self) -> None:
        super().__init__(503, "DB_UNAVAILABLE", retryable=True)


def _response(
    status_code: int,
    code: str,
    *,
    hr: str = "hr@acme.example",
    retryable: bool = False,
    retry_after_seconds: int | None = None,
) -> JSONResponse:
    from app.services.response_builder import error_message

    envelope = Envelope(
        request_id=REQUEST_ID.get(),
        status="error",
        code=code,
        message=error_message(
            code, hr=hr, n=retry_after_seconds if retry_after_seconds is not None else 0
        ),
        retryable=retryable,
        retry_after_seconds=retry_after_seconds,
    )
    headers = {}
    if retry_after_seconds is not None:
        headers["Retry-After"] = str(retry_after_seconds)
    return JSONResponse(
        status_code=status_code,
        content=envelope.model_dump(mode="json"),
        headers=headers,
    )


async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    if exc.status_code >= 500:
        log_event(
            logger,
            logging.ERROR,
            "request_error",
            error_code=exc.code,
            status=exc.status_code,
        )
    return _response(
        exc.status_code,
        exc.code,
        hr=request.app.state.settings.hr_contact,
        retryable=exc.retryable,
        retry_after_seconds=exc.retry_after_seconds,
    )


async def validation_error_handler(request: Request, _exc: RequestValidationError) -> JSONResponse:
    return _response(422, "VALIDATION_ERROR", hr=request.app.state.settings.hr_contact)


async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    mapping = {
        401: "UNAUTHENTICATED",
        413: "PAYLOAD_TOO_LARGE",
        422: "VALIDATION_ERROR",
        429: "RATE_LIMITED",
    }
    return _response(
        exc.status_code,
        mapping.get(exc.status_code, "INTERNAL_ERROR"),
        hr=request.app.state.settings.hr_contact,
    )


async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
    log_event(
        logger,
        logging.ERROR,
        "unhandled_error",
        error_code=type(exc).__name__,
    )
    return _response(500, "INTERNAL_ERROR", hr=request.app.state.settings.hr_contact)


async def operational_error_handler(request: Request, _exc: OperationalError) -> JSONResponse:
    return _response(
        503,
        "DB_UNAVAILABLE",
        hr=request.app.state.settings.hr_contact,
        retryable=True,
    )


async def integrity_error_handler(request: Request, _exc: IntegrityError) -> JSONResponse:
    return _response(
        500,
        "DATA_INTEGRITY",
        hr=request.app.state.settings.hr_contact,
    )


def exception_handlers() -> dict[Any, Any]:
    return {
        ApiError: api_error_handler,
        RequestValidationError: validation_error_handler,
        StarletteHTTPException: http_error_handler,
        OperationalError: operational_error_handler,
        IntegrityError: integrity_error_handler,
        Exception: unexpected_error_handler,
    }
