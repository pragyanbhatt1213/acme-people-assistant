import argparse
from datetime import date
from pathlib import Path
from typing import Any

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import delete, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.db.engine import create_database_engine
from app.db.models import (
    Employee,
    LeaveBalance,
    LeaveRequest,
    LeaveType,
    PolicySection,
)
from app.db.models import (
    Session as SessionModel,
)

SEED_YEAR = 2026

EMPLOYEES: tuple[dict[str, Any], ...] = (
    {
        "employee_code": "1001",
        "name": "Alex Morgan",
        "department": "Engineering",
        "designation": "Software Engineer",
        "manager_code": "1002",
        "join_date": "2022-03-14",
        "location": "Bengaluru",
    },
    {
        "employee_code": "1002",
        "name": "Priya Sharma",
        "department": "Engineering",
        "designation": "Engineering Manager",
        "manager_code": "1010",
        "join_date": "2020-07-01",
        "location": "Bengaluru",
    },
    {
        "employee_code": "1003",
        "name": "Rahul Verma",
        "department": "Engineering",
        "designation": "Software Engineer",
        "manager_code": "1002",
        "join_date": "2023-01-09",
        "location": "Pune",
    },
    {
        "employee_code": "1004",
        "name": "Sara Khan",
        "department": "Engineering",
        "designation": "QA Engineer",
        "manager_code": "1002",
        "join_date": "2021-09-20",
        "location": "Bengaluru",
    },
    {
        "employee_code": "1005",
        "name": "Daniel Lee",
        "department": "Engineering",
        "designation": "Software Engineer",
        "manager_code": "1002",
        "join_date": "2026-11-23",
        "location": "Pune",
    },
    {
        "employee_code": "1006",
        "name": "Meera Nair",
        "department": "HR",
        "designation": "HR Executive",
        "manager_code": "1011",
        "join_date": "2022-06-06",
        "location": "Mumbai",
    },
    {
        "employee_code": "1007",
        "name": "Karthik Iyer",
        "department": "Design",
        "designation": "UI Designer",
        "manager_code": "1008",
        "join_date": "2024-02-12",
        "location": "Chennai",
    },
    {
        "employee_code": "1008",
        "name": "Olivia Brown",
        "department": "Design",
        "designation": "Design Lead",
        "manager_code": "1010",
        "join_date": "2019-10-14",
        "location": "Mumbai",
    },
    {
        "employee_code": "1009",
        "name": "Arjun Mehta",
        "department": "Sales",
        "designation": "Sales Executive",
        "manager_code": "1010",
        "join_date": "2025-04-07",
        "location": "Delhi",
    },
    {
        "employee_code": "1010",
        "name": "Neha Kapoor",
        "department": "Executive",
        "designation": "VP Engineering",
        "manager_code": None,
        "join_date": "2018-01-15",
        "location": "Bengaluru",
    },
    {
        "employee_code": "1011",
        "name": "Vikram Singh",
        "department": "HR",
        "designation": "HR Manager",
        "manager_code": "1010",
        "join_date": "2019-03-04",
        "location": "Mumbai",
    },
    {
        "employee_code": "1012",
        "name": "Ishaan Rao",
        "department": "Sales",
        "designation": "Sales Associate",
        "manager_code": "1010",
        "join_date": "2023-08-21",
        "location": "Delhi",
        "is_active": False,
    },
)

LEAVE_TYPES = (
    ("Annual", 18, ["al", "earned"]),
    ("Sick", 10, ["sl", "medical"]),
    ("Casual", 8, ["cl"]),
)

BALANCES: dict[str, dict[str, tuple[int, int]]] = {
    "1001": {"Annual": (18, 6), "Sick": (10, 2), "Casual": (8, 3)},
    "1002": {"Annual": (18, 10), "Sick": (10, 0), "Casual": (8, 4)},
    "1003": {"Annual": (18, 9), "Sick": (10, 3), "Casual": (8, 5)},
    "1004": {"Annual": (18, 18), "Sick": (10, 4), "Casual": (8, 2)},
    "1005": {"Annual": (2, 0), "Sick": (1, 0), "Casual": (1, 0)},
    "1006": {"Annual": (18, 12), "Sick": (10, 5), "Casual": (8, 6)},
    "1007": {"Annual": (18, 4), "Sick": (10, 1), "Casual": (8, 1)},
    "1008": {"Annual": (18, 15), "Sick": (10, 0), "Casual": (8, 7)},
    "1009": {"Annual": (18, 7), "Sick": (10, 2)},
    "1010": {"Annual": (18, 3), "Sick": (10, 0), "Casual": (8, 0)},
    "1011": {"Annual": (18, 11), "Sick": (10, 6), "Casual": (8, 4)},
    "1012": {"Annual": (18, 0), "Sick": (10, 0), "Casual": (8, 0)},
}

EXPLICIT_REQUESTS = (
    ("1001", "Annual", "2026-02-16", "2026-02-17", "approved", 2),
    ("1001", "Annual", "2026-08-10", "2026-08-13", "approved", 4),
    ("1001", "Sick", "2026-05-06", "2026-05-07", "approved", 2),
    ("1001", "Casual", "2026-06-19", "2026-06-19", "approved", 1),
    ("1001", "Casual", "2026-09-04", "2026-09-04", "approved", 1),
    ("1001", "Casual", "2026-10-02", "2026-10-02", "approved", 1),
    ("1001", "Annual", "2026-12-22", "2026-12-24", "pending", 3),
    ("1001", "Casual", "2026-07-03", "2026-07-03", "rejected", 1),
    ("1004", "Annual", "2026-01-05", "2026-01-09", "approved", 5),
    ("1004", "Annual", "2026-04-20", "2026-04-24", "approved", 5),
    ("1004", "Annual", "2026-07-27", "2026-07-31", "approved", 5),
    ("1004", "Annual", "2026-12-01", "2026-12-03", "approved", 3),
    ("1004", "Sick", "2026-02-23", "2026-02-26", "approved", 4),
    ("1004", "Casual", "2026-05-22", "2026-05-22", "approved", 1),
    ("1004", "Casual", "2026-09-11", "2026-09-11", "approved", 1),
    ("1004", "Annual", "2026-12-28", "2026-12-30", "pending", 3),
    ("1009", "Annual", "2026-05-04", "2026-05-08", "approved", 5),
    ("1009", "Annual", "2026-12-14", "2026-12-15", "approved", 2),
    ("1009", "Sick", "2026-08-03", "2026-08-04", "approved", 2),
    ("1002", "Annual", "2026-04-06", "2026-04-10", "approved", 5),
    ("1002", "Annual", "2026-09-21", "2026-09-25", "approved", 5),
)

POLICIES = (
    (
        "LEAVE_TYPES",
        "Leave types and leave year",
        "Acme provides three types of leave: Annual, Sick and Casual. "
        "The leave year runs from 1 January to 31 December.",
    ),
    (
        "ANNUAL_QUOTA",
        "Annual leave entitlement",
        "Each full-time employee receives 18 days of Annual leave per leave year. "
        "Annual leave of more than 2 days must be requested at least 5 working days in advance.",
    ),
    (
        "SICK_QUOTA",
        "Sick leave entitlement",
        "Each full-time employee receives 10 days of Sick leave per leave year. "
        "A medical certificate is required for Sick leave of more than 2 consecutive days.",
    ),
    (
        "CASUAL_QUOTA",
        "Casual leave entitlement",
        "Each full-time employee receives 8 days of Casual leave per leave year. "
        "Casual leave may be taken for up to 3 consecutive days at a time.",
    ),
    (
        "NEW_JOINERS",
        "Leave for new joiners",
        "Leave for employees who join during a leave year is prorated by HR at the time of "
        "joining and shown in the employee's leave balance.",
    ),
    (
        "APPROVAL",
        "Approval and pending requests",
        "Leave requests are approved by the employee's reporting manager. A request stays "
        "pending until it is approved or rejected. Pending requests do not reduce the leave "
        "balance until they are approved.",
    ),
)


class SeedSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    admin_database_url: SecretStr


def _delete_seed_data(db: Session) -> None:
    db.execute(delete(SessionModel))
    db.execute(delete(LeaveRequest))
    db.execute(delete(LeaveBalance))
    db.execute(delete(PolicySection))
    db.execute(delete(Employee))
    db.execute(delete(LeaveType))


def _insert_employees(db: Session) -> dict[str, int]:
    employee_ids: dict[str, int] = {}
    manager_codes: dict[str, str | None] = {}
    for data in EMPLOYEES:
        employee = Employee(
            employee_code=data["employee_code"],
            name=data["name"],
            email=f"{data['name'].lower().replace(' ', '.')}@acme.example",
            department=data["department"],
            designation=data["designation"],
            join_date=date.fromisoformat(data["join_date"]),
            location=data["location"],
            is_active=data.get("is_active", True),
        )
        db.add(employee)
        manager_codes[data["employee_code"]] = data["manager_code"]
    db.flush()
    employee_ids.update(
        {
            code: employee_id
            for employee_id, code in db.execute(select(Employee.id, Employee.employee_code))
        }
    )
    for code, manager_code in manager_codes.items():
        if manager_code is not None:
            db.execute(
                Employee.__table__.update()
                .where(Employee.employee_code == code)
                .values(manager_id=employee_ids[manager_code])
            )
    return employee_ids


def _request_values(
    employee_id: int,
    leave_type_id: int,
    start: str,
    end: str,
    status: str,
    days: int,
) -> dict[str, Any]:
    return {
        "employee_id": employee_id,
        "leave_type_id": leave_type_id,
        "start_date": date.fromisoformat(start),
        "end_date": date.fromisoformat(end),
        "status": status,
        "days": days,
    }


def _insert_requests(
    db: Session, employee_ids: dict[str, int], leave_type_ids: dict[str, int]
) -> None:
    request_values = [
        _request_values(
            employee_ids[code],
            leave_type_ids[leave_type],
            start,
            end,
            status,
            days,
        )
        for code, leave_type, start, end, status, days in EXPLICIT_REQUESTS
    ]
    explicit_totals: dict[tuple[str, str], int] = {}
    for code, leave_type, _start, _end, status, days in EXPLICIT_REQUESTS:
        if status == "approved":
            key = (code, leave_type)
            explicit_totals[key] = explicit_totals.get(key, 0) + days
    for employee_index, (code, employee_balances) in enumerate(BALANCES.items()):
        if code == "1005":
            continue
        for type_index, (leave_type, (_allocated, used)) in enumerate(employee_balances.items()):
            outstanding = used - explicit_totals.get((code, leave_type), 0)
            if outstanding < 0:
                raise ValueError("Seed requests exceed configured used balances")
            if outstanding:
                start = date(2026, 3, 2 + employee_index)
                start = start.replace(day=min(start.day + type_index, 28))
                end = start.fromordinal(start.toordinal() + outstanding - 1)
                request_values.append(
                    {
                        "employee_id": employee_ids[code],
                        "leave_type_id": leave_type_ids[leave_type],
                        "start_date": start,
                        "end_date": end,
                        "status": "approved",
                        "days": outstanding,
                    }
                )
    db.execute(LeaveRequest.__table__.insert(), request_values)


def seed_database(engine: Engine, *, reset: bool = False) -> bool:
    with Session(engine) as db, db.begin():
        has_employees = db.execute(select(Employee.id).limit(1)).first() is not None
        if has_employees and not reset:
            return False
        if reset:
            _delete_seed_data(db)

        employee_ids = _insert_employees(db)
        leave_types = [
            LeaveType(name=name, annual_quota=quota, aliases=aliases)
            for name, quota, aliases in LEAVE_TYPES
        ]
        db.add_all(leave_types)
        db.flush()
        leave_type_ids = {leave_type.name: leave_type.id for leave_type in leave_types}

        balance_rows = [
            LeaveBalance(
                employee_id=employee_ids[code],
                leave_type_id=leave_type_ids[leave_type],
                year=SEED_YEAR,
                allocated=allocated,
                used=used,
            )
            for code, balances in BALANCES.items()
            for leave_type, (allocated, used) in balances.items()
        ]
        db.add_all(balance_rows)
        db.add_all(
            [
                PolicySection(
                    section_id=section_id,
                    title=title,
                    content=content,
                    version="1.0",
                    effective_from=date(2026, 1, 1),
                    status="approved",
                )
                for section_id, title, content in POLICIES
            ]
        )
        db.flush()
        _insert_requests(db, employee_ids, leave_type_ids)
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the Acme People database.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--if-empty", action="store_true")
    mode.add_argument("--reset", action="store_true")
    args = parser.parse_args()
    settings = SeedSettings()
    engine = create_database_engine(settings.admin_database_url.get_secret_value())
    try:
        seeded = seed_database(engine, reset=args.reset)
        print("Seed data inserted." if seeded else "Database already contains employees.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
