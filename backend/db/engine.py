"""Bounded PostgreSQL engine, used only by server-side code."""
from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import make_url

from backend.app.settings import Settings
from backend.db.connection import is_local_postgres


def make_engine(settings: Settings) -> Engine:
    secret = settings.runtime_database_url or (
        settings.database_url if settings.environment != "production" else None
    )
    if secret is None:
        raise ValueError("IMS_RUNTIME_DATABASE_URL is required for database access")
    url = make_url(secret.get_secret_value())
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername != "postgresql+psycopg":
        raise ValueError("Database URL must use PostgreSQL with Psycopg")
    runtime_role = url.username == "ims_runtime" or (
        url.host is not None
        and url.host.endswith(".pooler.supabase.com")
        and url.username is not None
        and url.username.startswith("ims_runtime.")
    )
    if settings.environment == "production" and not runtime_role:
        raise ValueError("Production database URL must use ims_runtime")
    connect_args: dict[str, str | int] = {"connect_timeout": 5}
    if not is_local_postgres(url):
        connect_args["sslmode"] = "require"
    return create_engine(
        url,
        pool_size=3,
        max_overflow=0,
        pool_pre_ping=True,
        connect_args=connect_args,
    )
