from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import TYPE_CHECKING

from sqlalchemy.orm import Session

from app.core.errors import DataIntegrityError
from app.guardrails.leave_type_matcher import (
    extract_leave_type_candidate,
    resolve_leave_type,
)
from app.repositories import leave_types, leaves
from app.schemas.widgets import (
    BalanceData,
    BalanceItem,
    BalanceTotals,
    HistoryData,
    HistoryItem,
)

if TYPE_CHECKING:
    from app.api.deps import Principal


@dataclass(frozen=True)
class BalanceResult:
    data: BalanceData | None
    error_code: str | None
    requested_type: str | None
    supported_types: tuple[str, ...]
    year: int


def _validate_balance_row(row: leaves.BalanceRow) -> bool:
    values = (row.allocated, row.used, row.remaining)
    if all(value is None for value in values):
        return False
    if any(value is None for value in values):
        raise DataIntegrityError()
    allocated, used, remaining = values
    if allocated < 0 or used < 0 or used > allocated or remaining != allocated - used:
        raise DataIntegrityError()
    return True


def get_my_balances(
    db: Session,
    principal: Principal,
    leave_type_raw: str | None = None,
    *,
    candidate_message: str | None = None,
    today: date | None = None,
) -> BalanceResult:
    on_date = today or datetime.now(UTC).date()
    year = on_date.year
    active_types = leave_types.list_active(db)
    supported = tuple(item.name for item in active_types)
    active_ids = {item.id for item in active_types}

    raw_type = leave_type_raw
    message_candidate = (
        extract_leave_type_candidate(candidate_message) if candidate_message is not None else None
    )
    if message_candidate is not None:
        message_resolution = resolve_leave_type(message_candidate, active_types)
        if message_resolution.status != "FOUND" or message_resolution.type is None:
            return BalanceResult(None, "LEAVE_TYPE_NOT_FOUND", message_candidate, supported, year)
        if raw_type is not None:
            model_resolution = resolve_leave_type(raw_type, active_types)
            if (
                model_resolution.status != "FOUND"
                or model_resolution.type is None
                or model_resolution.type.id != message_resolution.type.id
            ):
                return BalanceResult(
                    None,
                    "LEAVE_TYPE_NOT_FOUND",
                    message_candidate,
                    supported,
                    year,
                )
        raw_type = message_candidate
    resolved = resolve_leave_type(raw_type, active_types)
    if resolved.status == "NOT_FOUND":
        return BalanceResult(None, "LEAVE_TYPE_NOT_FOUND", None, supported, year)

    rows = leaves.get_balances(db, principal.employee_id, year)
    pending = leaves.get_pending_days_by_type(db, principal.employee_id, year)
    if len(rows) != len(active_ids) or {row.leave_type_id for row in rows} != active_ids:
        raise DataIntegrityError()
    if any(type_id not in active_ids or days < 0 for type_id, days in pending.items()):
        raise DataIntegrityError()
    row_by_type = {row.leave_type_id: row for row in rows}

    if resolved.status == "FOUND":
        assert resolved.type is not None
        row = row_by_type.get(resolved.type.id)
        if row is None or not _validate_balance_row(row):
            return BalanceResult(
                None,
                "BALANCE_RECORD_MISSING",
                resolved.type.name,
                supported,
                year,
            )
        return BalanceResult(
            BalanceData(
                year=year,
                items=[
                    BalanceItem(
                        leave_type=row.name,
                        allocated=row.allocated,
                        used=row.used,
                        remaining=row.remaining,
                        pending=pending.get(row.leave_type_id, 0),
                    )
                ],
                totals=None,
                totals_complete=True,
                unavailable_types=[],
            ),
            None,
            row.name,
            supported,
            year,
        )

    items: list[BalanceItem] = []
    unavailable: list[str] = []
    for row in rows:
        if not _validate_balance_row(row):
            unavailable.append(row.name)
            continue
        items.append(
            BalanceItem(
                leave_type=row.name,
                allocated=row.allocated,
                used=row.used,
                remaining=row.remaining,
                pending=pending.get(row.leave_type_id, 0),
            )
        )
    totals = BalanceTotals(
        allocated=sum(item.allocated for item in items),
        used=sum(item.used for item in items),
        remaining=sum(item.remaining for item in items),
    )
    return BalanceResult(
        BalanceData(
            year=year,
            items=items,
            totals=totals,
            totals_complete=not unavailable,
            unavailable_types=unavailable,
        ),
        None,
        None,
        supported,
        year,
    )


def get_my_history(db: Session, principal: Principal) -> HistoryData:
    rows = leaves.get_recent_requests(db, principal.employee_id, limit=10)
    try:
        items = [
            HistoryItem(
                leave_type=row.leave_type,
                start_date=row.start_date,
                end_date=row.end_date,
                days=row.days,
                status=row.status,
            )
            for row in rows
        ]
    except ValueError as exc:
        raise DataIntegrityError() from exc
    return HistoryData(items=items, limit=10)
