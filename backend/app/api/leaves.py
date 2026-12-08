from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import Principal, get_current_principal, get_db
from app.schemas.envelopes import Envelope
from app.services import leave_service, response_builder

router = APIRouter(prefix="/api/v1/leaves", tags=["leaves"])


@router.get("/balance", response_model=Envelope)
def my_balance(
    request: Request,
    principal: Annotated[Principal, Depends(get_current_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> Envelope:
    result = leave_service.get_my_balances(db, principal)
    return response_builder.balance_response(
        result, principal, request.app.state.settings.hr_contact
    )


@router.get("/history", response_model=Envelope)
def my_history(
    principal: Annotated[Principal, Depends(get_current_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> Envelope:
    data = leave_service.get_my_history(db, principal)
    return response_builder.history_response(data)
