from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import Employee, LeaveBalance, LeaveRequest, LeaveType, PolicySection


def _ids(db: Session) -> tuple[int, int]:
    employee_id = db.execute(
        select(Employee.id).where(Employee.employee_code == "1001")
    ).scalar_one()
    leave_type_id = db.execute(select(LeaveType.id).where(LeaveType.name == "Annual")).scalar_one()
    return employee_id, leave_type_id


@pytest.mark.parametrize(
    ("allocated", "used"),
    [(-1, 0), (10, -1), (2, 3), (18, 6)],
)
def test_balance_constraints_reject_invalid_values(
    db_session: Session, allocated: int, used: int
) -> None:
    employee_id, leave_type_id = _ids(db_session)
    row = LeaveBalance(
        employee_id=employee_id,
        leave_type_id=leave_type_id,
        year=2026,
        allocated=allocated,
        used=used,
    )
    with pytest.raises(IntegrityError):
        db_session.add(row)
        db_session.flush()
    db_session.rollback()


@pytest.mark.parametrize("invalid", ["end_before_start", "days_exceed_span", "bad_status"])
def test_leave_request_constraints_reject_invalid_values(db_session: Session, invalid: str) -> None:
    employee_id, leave_type_id = _ids(db_session)
    values = {
        "employee_id": employee_id,
        "leave_type_id": leave_type_id,
        "start_date": date(2026, 11, 1),
        "end_date": date(2026, 11, 2),
        "status": "approved",
        "days": 2,
    }
    if invalid == "end_before_start":
        values["end_date"] = date(2026, 10, 31)
    elif invalid == "days_exceed_span":
        values["days"] = 3
    else:
        values["status"] = "unknown"
    with pytest.raises(IntegrityError):
        db_session.add(LeaveRequest(**values))
        db_session.flush()
    db_session.rollback()


def test_employee_constraints_reject_duplicates_and_self_manager(db_session: Session) -> None:
    employee_id, _leave_type_id = _ids(db_session)
    existing = db_session.get(Employee, employee_id)
    assert existing is not None
    duplicate_code = Employee(
        employee_code=existing.employee_code,
        name="Duplicate Code",
        email="duplicate.code@acme.example",
        department="Test",
        designation="Tester",
        join_date=date(2020, 1, 1),
        location="Test",
    )
    with pytest.raises(IntegrityError):
        db_session.add(duplicate_code)
        db_session.flush()
    db_session.rollback()

    duplicate_email = Employee(
        employee_code="9997",
        name="Duplicate Email",
        email=existing.email,
        department="Test",
        designation="Tester",
        join_date=date(2020, 1, 1),
        location="Test",
    )
    with pytest.raises(IntegrityError):
        db_session.add(duplicate_email)
        db_session.flush()
    db_session.rollback()

    employee = Employee(
        employee_code="9998",
        name="Self Manager",
        email="self.manager@acme.example",
        department="Test",
        designation="Tester",
        join_date=date(2020, 1, 1),
        location="Test",
    )
    db_session.add(employee)
    db_session.flush()
    employee.manager_id = employee.id
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_policy_rejects_reserved_section_id(db_session: Session) -> None:
    db_session.add(
        PolicySection(
            section_id="NONE",
            title="Reserved",
            content="Not valid",
            version="1.0",
            effective_from=date(2026, 1, 1),
            status="approved",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()
