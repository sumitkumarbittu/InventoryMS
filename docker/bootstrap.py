"""Migrate the isolated Compose database and create its first local account."""

import os
from pathlib import Path

import psycopg
from alembic import command
from alembic.config import Config
from psycopg import sql
from sqlalchemy.engine import make_url

from backend.app.passwords import new_password
from scripts.security.manage_users import manage_account
from scripts.security.redaction import run_guarded


def main() -> None:
    admin = make_url(os.environ["IMS_DATABASE_URL"])
    if (
        admin.host is not None
        or admin.username != "postgres"
        or admin.database != "inventoryms"
        or admin.normalized_query != {"host": ("/var/run/postgresql",)}
    ):
        raise SystemExit("Bootstrap requires the isolated Compose database socket")

    with psycopg.connect(admin.render_as_string(hide_password=False)) as connection:
        connection.execute("SELECT pg_advisory_xact_lock(243795946)")
        command.upgrade(Config("alembic.ini"), "head")

        role = connection.execute("SELECT 1 FROM pg_roles WHERE rolname = 'ims_runtime'")
        if role.fetchone() is None:
            connection.execute(Path("backend/db/runtime_permissions.sql").read_text())
            connection.execute(sql.SQL("ALTER ROLE ims_runtime PASSWORD {}").format(
                sql.Literal(os.environ["IMS_LOCAL_DB_RUNTIME_PASSWORD"])
            ))

        account = connection.execute(
            "SELECT 1 FROM ims.app_users WHERE subject = %s", ("inventory-admin",)
        )
        if account.fetchone() is None:
            credentials = new_password(os.environ["IMS_LOCAL_WRITER_PASSWORD"])
            manage_account(connection, "inventory-admin", "writer", credentials)

    print("InventoryMS database and local sign-in are ready")


if __name__ == "__main__":
    run_guarded(main)
