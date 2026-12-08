from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from sqlalchemy.orm import Session

from app.core.errors import AuthenticationError, DataIntegrityError
from app.core.security import generate_token, hash_token
from app.repositories import employees, sessions
from app.schemas.auth import EmployeeSummary

if TYPE_CHECKING:
    from app.api.deps import Principal


def list_login_options(db: Session) -> list[EmployeeSummary]:
    return [
        EmployeeSummary(
            employee_code=row.employee_code,
            name=row.name,
            first_name=row.name.split()[0],
        )
        for row in employees.list_login_options(db)
    ]


def login(
    db: Session,
    employee_code: str,
    *,
    ttl_hours: int,
    token_factory: Callable[[], str] = generate_token,
    now: datetime | None = None,
) -> tuple[str, datetime, EmployeeSummary]:
    employee = employees.get_active_login_employee(db, employee_code)
    if employee is None:
        raise AuthenticationError("INVALID_LOGIN")
    current_time = now or datetime.now(UTC)
    expires_at = current_time + timedelta(hours=ttl_hours)
    token = token_factory()
    sessions.create(db, employee.employee_id, hash_token(token), expires_at)
    return (
        token,
        expires_at,
        EmployeeSummary(
            employee_code=employee.employee_code,
            name=employee.name,
            first_name=employee.name.split()[0],
        ),
    )


def get_session_identity(
    db: Session, token_hash: str, now: datetime
) -> tuple[sessions.SessionRow, employees.ProfileRow] | None:
    session = sessions.get_valid(db, token_hash, now)
    if session is None:
        return None
    profile = employees.get_profile(db, session.employee_id)
    if profile is None:
        raise DataIntegrityError()
    return session, profile


def logout(db: Session, principal: Principal, now: datetime | None = None) -> None:
    sessions.revoke(db, principal.session_id, now or datetime.now(UTC))
