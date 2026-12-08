from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import Engine, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.db.models import Employee
from app.repositories.sessions import create


@pytest.mark.parametrize(
    "statement",
    [
        "DROP TABLE employees",
        "UPDATE employees SET name = 'Modified' WHERE employee_code = '1001'",
        "INSERT INTO employees "
        "(employee_code, name, email, department, designation, join_date, location) "
        "VALUES ('9999', 'Forbidden', 'forbidden@acme.example', 'Test', 'Tester', "
        "'2020-01-01', 'Test')",
        "UPDATE leave_balances SET used = 0 WHERE employee_id = 1",
    ],
)
def test_acme_app_cannot_modify_or_drop_employees(app_role_engine: Engine, statement: str) -> None:
    with app_role_engine.connect() as connection:
        with pytest.raises(DBAPIError):
            connection.execute(text(statement))


def test_acme_app_can_insert_sessions(app_role_engine: Engine) -> None:
    with app_role_engine.connect() as connection:
        transaction = connection.begin()
        db = Session(bind=connection, join_transaction_mode="create_savepoint")
        try:
            employee_id = db.scalar(select(Employee.id).where(Employee.employee_code == "1001"))
            assert employee_id is not None
            session_id = create(
                db,
                employee_id,
                "b" * 64,
                datetime.now(UTC) + timedelta(hours=1),
            )
            assert session_id > 0
        finally:
            db.close()
            transaction.rollback()
