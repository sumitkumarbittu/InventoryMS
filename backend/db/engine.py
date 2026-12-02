"""Bounded PostgreSQL engine, used only by server-side code."""
from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import make_url

from backend.app.settings import Settings


def make_engine(settings: Settings) -> Engine:
    if settings.database_url is None:
        raise ValueError("IMS_DATABASE_URL is required for database access")
    url = make_url(settings.database_url.get_secret_value())
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername != "postgresql+psycopg":
        raise ValueError("Database URL must use PostgreSQL with Psycopg")
    connect_args: dict[str, str | int] = {"connect_timeout": 5}
    if url.host not in {"localhost", "127.0.0.1", "::1"}:
        connect_args["sslmode"] = "require"
    return create_engine(
        url,
        pool_size=3,
        max_overflow=0,
        pool_pre_ping=True,
        connect_args=connect_args,
    )
