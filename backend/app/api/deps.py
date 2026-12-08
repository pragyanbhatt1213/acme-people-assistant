from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.errors import ApiError, AuthenticationError
from app.core.security import hash_token
from app.services import auth_service


@dataclass(frozen=True, slots=True)
class Principal:
    employee_id: int
    employee_code: str
    name: str
    first_name: str
    session_id: int


def get_db(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine) as db, db.begin():
        yield db


def get_current_principal(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> Principal:
    if request.query_params:
        raise ApiError(422, "VALIDATION_ERROR")
    authorization = request.headers.get("authorization")
    if authorization is None:
        raise AuthenticationError()
    scheme, separator, token = authorization.partition(" ")
    if scheme.casefold() != "bearer" or not separator or not token or " " in token:
        raise AuthenticationError()
    token_digest = hash_token(token)
    identity = auth_service.get_session_identity(db, token_digest, datetime.now(UTC))
    if identity is None:
        request.app.state.history_store.clear_token_hash(token_digest)
        raise AuthenticationError()
    session, profile = identity
    request.app.state.history_store.register_session(session.id, token_digest, session.expires_at)
    return Principal(
        employee_id=session.employee_id,
        employee_code=profile.employee_code,
        name=profile.name,
        first_name=profile.name.split()[0],
        session_id=session.id,
    )
