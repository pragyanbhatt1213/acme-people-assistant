from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import insert, select, update
from sqlalchemy.orm import Session as DbSession

from app.db.models import Employee, Session


@dataclass(frozen=True)
class SessionRow:
    id: int
    employee_id: int
    expires_at: datetime
    revoked_at: datetime | None


def create(db: DbSession, employee_id: int, token_hash: str, expires_at: datetime) -> int:
    statement = (
        insert(Session)
        .values(employee_id=employee_id, token_hash=token_hash, expires_at=expires_at)
        .returning(Session.id)
    )
    return db.execute(statement).scalar_one()


def get_valid(db: DbSession, token_hash: str, now: datetime) -> SessionRow | None:
    statement = (
        select(Session.id, Session.employee_id, Session.expires_at, Session.revoked_at)
        .join(Employee, Employee.id == Session.employee_id)
        .where(
            Session.token_hash == token_hash,
            Session.revoked_at.is_(None),
            Session.expires_at > now,
            Employee.is_active.is_(True),
        )
    )
    row = db.execute(statement).one_or_none()
    return SessionRow(*row) if row is not None else None


def revoke(db: DbSession, session_id: int, now: datetime) -> None:
    db.execute(update(Session).where(Session.id == session_id).values(revoked_at=now))
