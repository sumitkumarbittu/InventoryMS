"""Alembic environment with explicit server-only connection settings."""
import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.engine import URL, make_url
from sqlalchemy.pool import NullPool

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)


def database_url() -> URL:
    raw = os.environ.get("IMS_DATABASE_URL")
    if not raw:
        raise RuntimeError("Set IMS_DATABASE_URL to an explicit migration database")
    url = make_url(raw)
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername != "postgresql+psycopg":
        raise RuntimeError("Phase 02 migrations require PostgreSQL via Psycopg")
    if url.host not in {"localhost", "127.0.0.1", "::1"} and (
        os.environ.get("IMS_ALLOW_REMOTE_MIGRATION") != "yes"
    ):
        raise RuntimeError("Remote migrations require IMS_ALLOW_REMOTE_MIGRATION=yes")
    return url


if context.is_offline_mode():
    raise RuntimeError("Offline SQL generation is not enabled for this migration")

url = database_url()
connect_args: dict[str, str | int] = {"connect_timeout": 5}
if url.host not in {"localhost", "127.0.0.1", "::1"}:
    connect_args["sslmode"] = "require"
engine = create_engine(url, poolclass=NullPool, connect_args=connect_args)
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=None, include_schemas=True)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
