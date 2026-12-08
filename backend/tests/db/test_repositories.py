from datetime import UTC, date, datetime, time, timedelta
from unittest.mock import Mock

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db.models import Employee, LeaveRequest, LeaveType, PolicySection
from app.repositories import employees, leave_types, leaves, policies, sessions


def _employee_id(db: Session, code: str) -> int:
    return db.execute(select(Employee.id).where(Employee.employee_code == code)).scalar_one()


def _leave_type_id(db: Session, name: str) -> int:
    return db.execute(select(LeaveType.id).where(LeaveType.name == name)).scalar_one()


def test_repository_does_not_turn_database_errors_into_empty_results() -> None:
    db = Mock(spec=Session)
    db.execute.side_effect = OperationalError("SELECT", {}, RuntimeError("database unavailable"))
    with pytest.raises(OperationalError):
        leaves.get_balances(db, 1001, 2026)


def test_employee_repository_found_missing_and_login_lists(db_session: Session) -> None:
    profile = employees.get_profile(db_session, _employee_id(db_session, "1001"))
    assert profile is not None
    assert profile.employee_code == "1001"
    assert profile.manager_name == "Priya Sharma"
    assert not hasattr(profile, "email")
    assert employees.get_profile(db_session, -1) is None

    options = employees.list_login_options(db_session)
    assert len(options) == 11
    assert all(option.employee_code != "1012" for option in options)
    name_rows = employees.list_name_tokens(db_session)
    assert len(name_rows) == 12
    inactive = next(row for row in name_rows if row.employee_code == "1012")
    assert inactive.name == "Ishaan Rao"
    assert inactive.email == "ishaan.rao@acme.example"
    assert inactive.employee_id == _employee_id(db_session, "1012")
    assert all(row.employee_code and row.email for row in name_rows)


def test_active_leave_types_only(db_session: Session) -> None:
    rows = leave_types.list_active(db_session)
    assert [(row.name, row.aliases) for row in rows] == [
        ("Annual", ["al", "earned"]),
        ("Sick", ["sl", "medical"]),
        ("Casual", ["cl"]),
    ]


def test_left_join_distinguishes_zero_from_missing(db_session: Session) -> None:
    sara_rows = leaves.get_balances(db_session, _employee_id(db_session, "1004"), 2026)
    annual = next(row for row in sara_rows if row.name == "Annual")
    assert annual.remaining == 0

    arjun_rows = leaves.get_balances(db_session, _employee_id(db_session, "1009"), 2026)
    casual = next(row for row in arjun_rows if row.name == "Casual")
    assert casual.allocated is None
    assert casual.used is None
    assert casual.remaining is None


def test_history_empty_order_and_limit(db_session: Session) -> None:
    daniel_id = _employee_id(db_session, "1005")
    assert leaves.get_recent_requests(db_session, daniel_id) == []

    annual_id = _leave_type_id(db_session, "Annual")
    db_session.add_all(
        [
            LeaveRequest(
                employee_id=daniel_id,
                leave_type_id=annual_id,
                start_date=date(2025, 1, 1) + timedelta(days=offset),
                end_date=date(2025, 1, 1) + timedelta(days=offset),
                status="approved" if offset % 2 else "rejected",
                days=1,
            )
            for offset in range(12)
        ]
    )
    db_session.flush()
    latest_ten = leaves.get_recent_requests(db_session, daniel_id)
    assert len(latest_ten) == 10
    assert latest_ten[0].start_date == date(2025, 1, 12)
    assert latest_ten[-1].start_date == date(2025, 1, 3)

    alex_id = _employee_id(db_session, "1001")
    rows = leaves.get_recent_requests(db_session, alex_id)
    assert len(rows) == 8
    assert [(row.start_date, row.id) for row in rows] == sorted(
        ((row.start_date, row.id) for row in rows), reverse=True
    )
    limited = leaves.get_recent_requests(db_session, alex_id, limit=3)
    assert len(limited) == 3
    assert limited == rows[:3]


def test_pending_days_are_type_scoped_and_calendar_year_filtered(db_session: Session) -> None:
    alex_id = _employee_id(db_session, "1001")
    annual_id = _leave_type_id(db_session, "Annual")
    assert leaves.get_pending_days_by_type(db_session, alex_id, 2026) == {annual_id: 3}


def test_policy_queries_filter_status_and_dates_and_choose_latest(db_session: Session) -> None:
    db_session.add_all(
        [
            PolicySection(
                section_id="ANNUAL_QUOTA",
                title="Latest annual rules",
                content="Latest content.",
                version="1.1",
                effective_from=date(2026, 2, 1),
                status="approved",
            ),
            PolicySection(
                section_id="ANNUAL_QUOTA",
                title="Future annual rules",
                content="Future content.",
                version="2.0",
                effective_from=date(2027, 1, 1),
                status="approved",
            ),
            PolicySection(
                section_id="DRAFT_ONLY",
                title="Draft rules",
                content="Draft content.",
                version="1.0",
                effective_from=date(2026, 1, 1),
                status="draft",
            ),
            PolicySection(
                section_id="EXPIRED_ONLY",
                title="Expired rules",
                content="Expired content.",
                version="1.0",
                effective_from=date(2025, 1, 1),
                effective_until=date(2025, 12, 31),
                status="approved",
            ),
        ]
    )
    db_session.flush()

    refs = policies.list_active_refs(db_session, date(2026, 12, 6))
    assert "DRAFT_ONLY" not in {row.section_id for row in refs}
    assert "EXPIRED_ONLY" not in {row.section_id for row in refs}
    annual_ref = next(row for row in refs if row.section_id == "ANNUAL_QUOTA")
    assert annual_ref.title == "Latest annual rules"

    section = policies.get_active_section(db_session, "ANNUAL_QUOTA", date(2026, 12, 6))
    assert section is not None
    assert (section.section_id, section.content) == ("ANNUAL_QUOTA", "Latest content.")
    for section_id in ("DRAFT_ONLY", "EXPIRED_ONLY", "FUTURE_ONLY"):
        assert policies.get_active_section(db_session, section_id, date(2026, 12, 6)) is None


def test_session_repository_create_validate_and_revoke(db_session: Session) -> None:
    employee_id = _employee_id(db_session, "1001")
    now_datetime = datetime.combine(date(2026, 12, 6), time.min, tzinfo=UTC)
    sessions.create(
        db_session,
        employee_id,
        "c" * 64,
        datetime(2026, 12, 5, tzinfo=UTC),
    )
    inactive_employee_id = _employee_id(db_session, "1012")
    sessions.create(
        db_session,
        inactive_employee_id,
        "d" * 64,
        datetime(2026, 12, 7, tzinfo=UTC),
    )
    assert sessions.get_valid(db_session, "c" * 64, now_datetime) is None
    assert sessions.get_valid(db_session, "d" * 64, now_datetime) is None

    session_id = sessions.create(
        db_session,
        employee_id,
        "a" * 64,
        datetime(2026, 12, 7, tzinfo=UTC),
    )
    found = sessions.get_valid(db_session, "a" * 64, now_datetime)
    assert found is not None
    assert found.id == session_id
    assert sessions.get_valid(db_session, "missing", now_datetime) is None
    sessions.revoke(db_session, session_id, now_datetime)
    assert sessions.get_valid(db_session, "a" * 64, now_datetime) is None
