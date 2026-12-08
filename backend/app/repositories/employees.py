from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Employee


@dataclass(frozen=True)
class ProfileRow:
    employee_code: str
    name: str
    department: str
    designation: str
    manager_name: str | None
    join_date: date
    location: str


@dataclass(frozen=True)
class LoginOption:
    employee_code: str
    name: str


@dataclass(frozen=True)
class NameRow:
    employee_id: int
    name: str
    employee_code: str
    email: str


@dataclass(frozen=True)
class LoginEmployee:
    employee_id: int
    employee_code: str
    name: str


def get_active_login_employee(db: Session, employee_code: str) -> LoginEmployee | None:
    statement = select(Employee.id, Employee.employee_code, Employee.name).where(
        Employee.employee_code == employee_code,
        Employee.is_active.is_(True),
    )
    row = db.execute(statement).one_or_none()
    return LoginEmployee(*row) if row is not None else None


def get_profile(db: Session, employee_id: int) -> ProfileRow | None:
    manager = Employee.__table__.alias("manager")
    statement = (
        select(
            Employee.employee_code,
            Employee.name,
            Employee.department,
            Employee.designation,
            manager.c.name.label("manager_name"),
            Employee.join_date,
            Employee.location,
        )
        .select_from(Employee)
        .outerjoin(manager, manager.c.id == Employee.manager_id)
        .where(Employee.id == employee_id)
    )
    row = db.execute(statement).one_or_none()
    if row is None:
        return None
    return ProfileRow(*row)


def list_login_options(db: Session) -> list[LoginOption]:
    statement = (
        select(Employee.employee_code, Employee.name)
        .where(Employee.is_active.is_(True))
        .order_by(Employee.employee_code)
    )
    return [LoginOption(*row) for row in db.execute(statement)]


def list_name_tokens(db: Session) -> list[NameRow]:
    statement = select(
        Employee.id,
        Employee.name,
        Employee.employee_code,
        Employee.email,
    ).order_by(Employee.id)
    return [NameRow(*row) for row in db.execute(statement)]
