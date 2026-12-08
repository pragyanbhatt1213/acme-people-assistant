from math import ceil
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import Principal, get_current_principal, get_db
from app.core.errors import ApiError
from app.schemas.chat import ChatRequest
from app.schemas.envelopes import Envelope

router = APIRouter(prefix="/api/v1", tags=["chat"])


def enforce_chat_rate_limit(
    request: Request,
    principal: Annotated[Principal, Depends(get_current_principal)],
) -> None:
    retry_after = request.app.state.chat_limiter.consume(str(principal.employee_id))
    if retry_after is not None:
        seconds = max(1, ceil(retry_after))
        raise ApiError(
            429,
            "RATE_LIMITED",
            retryable=True,
            retry_after_seconds=seconds,
        )


@router.post("/chat", response_model=Envelope)
def chat(
    payload: ChatRequest,
    request: Request,
    response: Response,
    principal: Annotated[Principal, Depends(get_current_principal)],
    _rate_limit: Annotated[None, Depends(enforce_chat_rate_limit)],
    db: Annotated[Session, Depends(get_db)],
) -> Envelope:
    envelope = request.app.state.chat_orchestrator.handle(db, principal, payload)
    if envelope.code == "LLM_UNAVAILABLE":
        response.status_code = 503
    elif envelope.code == "INTERNAL_ERROR":
        response.status_code = 500
    return envelope
