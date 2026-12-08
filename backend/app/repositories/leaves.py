from dataclasses import dataclass
from datetime import date

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.db.models import LeaveBalance, LeaveRequest, LeaveType


@dataclass(frozen=True)
class BalanceRow:
    leave_type_id: int
    name: str
    allocated: int | None
    used: int | None
    remaining: int | None


@dataclass(frozen=True)
class RequestRow:
    id: int
    leave_type: str
    start_date: date
    end_date: date
    status: str
    days: int


def get_balances(db: Session, employee_id: int, year: int) -> list[BalanceRow]:
    join_condition = and_(
        LeaveBalance.leave_type_id == LeaveType.id,
        LeaveBalance.employee_id == employee_id,
        LeaveBalance.year == year,
    )
    statement = (
        select(
            LeaveType.id.label("leave_type_id"),
            LeaveType.name,
            LeaveBalance.allocated,
            LeaveBalance.used,
            LeaveBalance.remaining,
        )
        .select_from(LeaveType)
        .outerjoin(LeaveBalance, join_condition)
        .where(LeaveType.is_active.is_(True))
        .order_by(LeaveType.id)
    )
    return [BalanceRow(*row) for row in db.execute(statement)]


def get_pending_days_by_type(db: Session, employee_id: int, year: int) -> dict[int, int]:
    year_start = date(year, 1, 1)
    next_year_start = date(year + 1, 1, 1)
    statement = (
        select(LeaveRequest.leave_type_id, func.sum(LeaveRequest.days))
        .where(
            LeaveRequest.employee_id == employee_id,
            LeaveRequest.status == "pending",
            LeaveRequest.start_date >= year_start,
            LeaveRequest.start_date < next_year_start,
        )
        .group_by(LeaveRequest.leave_type_id)
    )
    return {leave_type_id: days for leave_type_id, days in db.execute(statement)}


def get_recent_requests(db: Session, employee_id: int, limit: int = 10) -> list[RequestRow]:
    statement = (
        select(
            LeaveRequest.id,
            LeaveType.name.label("leave_type"),
            LeaveRequest.start_date,
            LeaveRequest.end_date,
            LeaveRequest.status,
            LeaveRequest.days,
        )
        .join(LeaveType, LeaveType.id == LeaveRequest.leave_type_id)
        .where(LeaveRequest.employee_id == employee_id)
        .order_by(LeaveRequest.start_date.desc(), LeaveRequest.id.desc())
        .limit(limit)
    )
    return [RequestRow(*row) for row in db.execute(statement)]
