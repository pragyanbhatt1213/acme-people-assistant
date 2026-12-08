from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import LeaveType


@dataclass(frozen=True)
class LeaveTypeRow:
    id: int
    name: str
    aliases: list[str]


def list_active(db: Session) -> list[LeaveTypeRow]:
    statement = (
        select(LeaveType.id, LeaveType.name, LeaveType.aliases)
        .where(LeaveType.is_active.is_(True))
        .order_by(LeaveType.id)
    )
    return [LeaveTypeRow(row.id, row.name, list(row.aliases)) for row in db.execute(statement)]
