from dataclasses import dataclass
from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from app.repositories import policies


@dataclass(frozen=True)
class PolicyNotCovered:
    pass


def list_active_refs(db: Session, on_date: date) -> list[policies.PolicyRef]:
    return policies.list_active_refs(db, on_date)


def lookup(
    db: Session, section_id: str, on_date: date | None = None
) -> policies.PolicySection | PolicyNotCovered:
    if section_id == "NONE":
        return PolicyNotCovered()
    section = policies.get_active_section(db, section_id, on_date or datetime.now(UTC).date())
    if section is None:
        return PolicyNotCovered()
    return section
