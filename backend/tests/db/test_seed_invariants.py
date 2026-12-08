from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Employee, LeaveBalance, LeaveRequest, LeaveType, PolicySection


def test_generated_remaining_matches_allocated_minus_used(db_session: Session) -> None:
    rows = db_session.execute(
        select(LeaveBalance.allocated, LeaveBalance.used, LeaveBalance.remaining)
    )
    assert all(row.remaining == row.allocated - row.used for row in rows)


def test_br9_used_equals_approved_request_days(db_session: Session) -> None:
    approved_totals = (
        select(
            LeaveRequest.employee_id.label("employee_id"),
            LeaveRequest.leave_type_id.label("leave_type_id"),
            func.extract("year", LeaveRequest.start_date).label("year"),
            func.sum(LeaveRequest.days).label("days"),
        )
        .where(LeaveRequest.status == "approved")
        .group_by(
            LeaveRequest.employee_id,
            LeaveRequest.leave_type_id,
            func.extract("year", LeaveRequest.start_date),
        )
        .subquery()
    )
    rows = db_session.execute(
        select(LeaveBalance.used, func.coalesce(approved_totals.c.days, 0)).outerjoin(
            approved_totals,
            (approved_totals.c.employee_id == LeaveBalance.employee_id)
            & (approved_totals.c.leave_type_id == LeaveBalance.leave_type_id)
            & (approved_totals.c.year == LeaveBalance.year),
        )
    )
    assert all(used == approved_days for used, approved_days in rows)


def test_br10_seed_quotas_match_policy_content(db_session: Session) -> None:
    quota_by_name = {
        name: quota
        for name, quota in db_session.execute(select(LeaveType.name, LeaveType.annual_quota))
    }
    policies = {
        section_id: content
        for section_id, content in db_session.execute(
            select(PolicySection.section_id, PolicySection.content)
        )
    }
    assert "18 days of Annual" in policies["ANNUAL_QUOTA"]
    assert "10 days of Sick" in policies["SICK_QUOTA"]
    assert "8 days of Casual" in policies["CASUAL_QUOTA"]
    assert quota_by_name == {"Annual": 18, "Sick": 10, "Casual": 8}


def test_seed_edge_cases(db_session: Session) -> None:
    employees_by_code = {
        code: employee_id
        for employee_id, code in db_session.execute(select(Employee.id, Employee.employee_code))
    }
    annual_id = db_session.execute(
        select(LeaveType.id).where(LeaveType.name == "Annual")
    ).scalar_one()
    casual_id = db_session.execute(
        select(LeaveType.id).where(LeaveType.name == "Casual")
    ).scalar_one()

    assert (
        db_session.scalar(
            select(func.count())
            .select_from(Employee)
            .where(Employee.manager_id == employees_by_code["1002"])
        )
        >= 3
    )
    assert (
        db_session.scalar(
            select(func.count())
            .select_from(LeaveRequest)
            .where(LeaveRequest.employee_id == employees_by_code["1005"])
        )
        == 0
    )
    sara_annual = db_session.execute(
        select(LeaveBalance.remaining).where(
            LeaveBalance.employee_id == employees_by_code["1004"],
            LeaveBalance.leave_type_id == annual_id,
        )
    ).scalar_one()
    assert sara_annual == 0
    arjun_casual_count = db_session.scalar(
        select(func.count())
        .select_from(LeaveBalance)
        .where(
            LeaveBalance.employee_id == employees_by_code["1009"],
            LeaveBalance.leave_type_id == casual_id,
        )
    )
    assert arjun_casual_count == 0
    isha_active = db_session.scalar(
        select(Employee.is_active).where(Employee.employee_code == "1012")
    )
    assert isha_active is False
