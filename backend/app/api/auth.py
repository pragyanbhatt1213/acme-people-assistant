from math import ceil
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import Principal, get_current_principal, get_db
from app.core.errors import ApiError
from app.core.request_context import REQUEST_ID
from app.schemas.auth import (
    EmployeeSummary,
    LoginOption,
    LoginRequest,
    LoginResponse,
    MeResponse,
)
from app.services import auth_service, response_builder

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.get("/employees", response_model=list[LoginOption])
def list_login_employees(
    request: Request, db: Annotated[Session, Depends(get_db)]
) -> list[LoginOption]:
    settings = request.app.state.settings
    if not settings.mock_login_enabled:
        raise ApiError(404, "INTERNAL_ERROR")
    return [
        LoginOption(employee_code=row.employee_code, name=row.name)
        for row in auth_service.list_login_options(db)
    ]


@router.post("/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> LoginResponse:
    settings = request.app.state.settings
    if not settings.mock_login_enabled:
        raise ApiError(404, "INTERNAL_ERROR")
    client_ip = request.client.host if request.client is not None else "unknown"
    retry_after = request.app.state.login_limiter.consume(client_ip)
    if retry_after is not None:
        seconds = max(1, ceil(retry_after))
        raise ApiError(
            429,
            "RATE_LIMITED",
            retryable=True,
            retry_after_seconds=seconds,
        )
    token, expires_at, employee = auth_service.login(
        db, payload.employee_code, ttl_hours=settings.session_ttl_hours
    )
    response.headers["Cache-Control"] = "no-store"
    return LoginResponse(
        request_id=REQUEST_ID.get(),
        token=token,
        expires_at=expires_at,
        employee=employee,
    )


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    principal: Annotated[Principal, Depends(get_current_principal)],
    db: Annotated[Session, Depends(get_db)],
):
    response.headers["Cache-Control"] = "no-store"
    auth_service.logout(db, principal)
    request.app.state.history_store.clear(principal.session_id)
    return response_builder.logout_response()


@router.get("/me", response_model=MeResponse)
def me(principal: Annotated[Principal, Depends(get_current_principal)]) -> MeResponse:
    return MeResponse(
        request_id=REQUEST_ID.get(),
        employee=EmployeeSummary(
            employee_code=principal.employee_code,
            name=principal.name,
            first_name=principal.first_name,
        ),
    )
