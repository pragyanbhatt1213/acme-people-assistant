from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.selectable import Subquery

from app.db.models import PolicySection as PolicySectionModel


@dataclass(frozen=True)
class PolicyRef:
    section_id: str
    title: str


@dataclass(frozen=True)
class PolicySection:
    section_id: str
    title: str
    content: str
    version: str
    effective_from: date


def _ranked_sections(on_date: date) -> Subquery:
    return (
        select(
            PolicySectionModel.id.label("id"),
            PolicySectionModel.section_id.label("section_id"),
            PolicySectionModel.title.label("title"),
            PolicySectionModel.content.label("content"),
            PolicySectionModel.version.label("version"),
            PolicySectionModel.effective_from.label("effective_from"),
            func.row_number()
            .over(
                partition_by=PolicySectionModel.section_id,
                order_by=(
                    PolicySectionModel.effective_from.desc(),
                    PolicySectionModel.id.desc(),
                ),
            )
            .label("rank"),
        )
        .where(
            PolicySectionModel.status == "approved",
            PolicySectionModel.effective_from <= on_date,
            (PolicySectionModel.effective_until.is_(None))
            | (PolicySectionModel.effective_until >= on_date),
        )
        .subquery()
    )


def list_active_refs(db: Session, on_date: date) -> list[PolicyRef]:
    ranked = _ranked_sections(on_date)
    statement = (
        select(ranked.c.section_id, ranked.c.title)
        .where(ranked.c.rank == 1)
        .order_by(ranked.c.section_id)
    )
    return [PolicyRef(*row) for row in db.execute(statement)]


def get_active_section(db: Session, section_id: str, on_date: date) -> PolicySection | None:
    ranked = _ranked_sections(on_date)
    statement = (
        select(
            ranked.c.section_id,
            ranked.c.title,
            ranked.c.content,
            ranked.c.version,
            ranked.c.effective_from,
        )
        .where(ranked.c.rank == 1, ranked.c.section_id == section_id)
    )
    row = db.execute(statement).one_or_none()
    return PolicySection(*row) if row is not None else None
