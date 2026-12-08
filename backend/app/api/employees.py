from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import Principal, get_current_principal, get_db
from app.schemas.envelopes import Envelope
from app.services import profile_service, response_builder

router = APIRouter(prefix="/api/v1/employees", tags=["employees"])


@router.get("/me", response_model=Envelope)
def my_profile(
    request: Request,
    principal: Annotated[Principal, Depends(get_current_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> Envelope:
    data = profile_service.get_my_profile(db, principal)
    return response_builder.profile_response(data, principal)
