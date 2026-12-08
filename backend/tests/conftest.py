from collections.abc import Iterator
from pathlib import Path

import pytest
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import Engine, inspect, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import Session
from starlette.testclient import TestClient

from app.db.engine import create_database_engine
from app.db.models import Session as SessionModel
from app.seed import seed_database

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_FILE = ROOT / "db" / "schema.sql"
TEST_DATABASE = "acme_test"


class TestSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    admin_database_url: SecretStr
    app_db_user: str = "acme_app"
    app_db_password: SecretStr


def _connection_url(url: str) -> URL:
    parsed = make_url(url)
    if parsed.host == "db":
        parsed = parsed.set(host="localhost")
    return parsed


def _apply_schema(engine: Engine) -> None:
    schema_lines = (
        line.split("--", maxsplit=1)[0] for line in SCHEMA_FILE.read_text().splitlines()
    )
    schema_text = "\n".join(schema_lines)
    with engine.begin() as connection:
        for statement in schema_text.split(";"):
            if statement.strip():
                connection.exec_driver_sql(statement)


def _ensure_test_database(admin_url: str) -> Engine:
    connection_url = _connection_url(admin_url)
    admin_engine = create_database_engine(connection_url.render_as_string(hide_password=False))
    with admin_engine.connect() as connection:
        exists = connection.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :database_name"),
            {"database_name": TEST_DATABASE},
        ).scalar_one_or_none()
    if exists is None:
        with admin_engine.execution_options(isolation_level="AUTOCOMMIT").connect() as connection:
            connection.exec_driver_sql("CREATE DATABASE acme_test")
    test_url = connection_url.set(database=TEST_DATABASE)
    test_engine = create_database_engine(test_url.render_as_string(hide_password=False))
    admin_engine.dispose()
    return test_engine


def _grant_app_role(engine: Engine, settings: TestSettings) -> None:
    with engine.begin() as connection:
        role_exists = connection.execute(
            text("SELECT 1 FROM pg_roles WHERE rolname = :role_name"),
            {"role_name": settings.app_db_user},
        ).scalar_one_or_none()
        if role_exists is None:
            raise RuntimeError("The acme_app role must be initialized before database tests.")
        connection.exec_driver_sql("GRANT CONNECT ON DATABASE acme_test TO acme_app")
        connection.exec_driver_sql("GRANT USAGE ON SCHEMA public TO acme_app")
        connection.exec_driver_sql(
            "GRANT SELECT ON employees, leave_types, leave_balances, "
            "leave_requests, policy_sections TO acme_app"
        )
        connection.exec_driver_sql("GRANT SELECT, INSERT, UPDATE ON sessions TO acme_app")
        connection.exec_driver_sql("GRANT USAGE, SELECT ON SEQUENCE sessions_id_seq TO acme_app")


@pytest.fixture(scope="session")
def database_engine() -> Iterator[Engine]:
    settings = TestSettings()
    engine = _ensure_test_database(settings.admin_database_url.get_secret_value())
    if not inspect(engine).has_table("employees"):
        _apply_schema(engine)
    _grant_app_role(engine, settings)
    seed_database(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(database_engine: Engine) -> Iterator[Session]:
    connection = database_engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture(scope="session")
def app_role_engine(database_engine: Engine) -> Iterator[Engine]:
    settings = TestSettings()
    admin_url = _connection_url(settings.admin_database_url.get_secret_value())
    app_url = admin_url.set(
        database=TEST_DATABASE,
        username=settings.app_db_user,
        password=settings.app_db_password.get_secret_value(),
    )
    engine = create_database_engine(app_url.render_as_string(hide_password=False))
    yield engine
    engine.dispose()


@pytest.fixture
def api_client(database_engine: Engine) -> Iterator[TestClient]:
    from app.core.config import Settings
    from app.main import create_app

    client = TestClient(create_app(Settings(), engine=database_engine))
    with client:
        yield client
    with Session(database_engine) as db, db.begin():
        db.query(SessionModel).delete()
