from sqlalchemy import Engine, create_engine

from app.core.config import Settings, get_settings


def create_database_engine(database_url: str, *, pool_size: int = 5) -> Engine:
    return create_engine(
        database_url,
        connect_args={"options": "-c statement_timeout=3000"},
        pool_pre_ping=True,
        pool_size=pool_size,
    )


def get_engine(settings: Settings | None = None) -> Engine:
    configured = settings or get_settings()
    return create_database_engine(configured.database_url.get_secret_value())
