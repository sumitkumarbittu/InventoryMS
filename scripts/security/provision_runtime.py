"""Provision a private runtime login secret after applying runtime_permissions.sql.

Run from the repository root with an admin DSN in IMS_DATABASE_URL. The output
file is ignored by Git and must be copied into the FastAPI server secret store.
"""

import argparse
import os
import secrets
import sys
from pathlib import Path

import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.security.redaction import run_guarded


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    admin_raw = os.environ.get("IMS_DATABASE_URL")
    if not admin_raw:
        raise SystemExit("IMS_DATABASE_URL must contain the migration administrator DSN")
    admin_url = make_url(admin_raw).set(drivername="postgresql")
    if admin_url.username == "ims_runtime":
        raise SystemExit("A migration administrator DSN is required")
    if args.output.exists():
        raise SystemExit("Output already exists; refusing to rotate the runtime secret")
    if not args.output.name.endswith(".env"):
        raise SystemExit("Output must be an ignored .env file")
    password = secrets.token_urlsafe(36)
    runtime_user = "ims_runtime"
    if admin_url.host and admin_url.host.endswith(".pooler.supabase.com"):
        _, separator, project_ref = (admin_url.username or "").partition(".")
        if not separator or not project_ref:
            raise SystemExit("Use the full Supabase session-pooler administrator username")
        runtime_user = f"{runtime_user}.{project_ref}"
    runtime_url = admin_url.set(username=runtime_user, password=password)
    runtime_dsn = runtime_url.render_as_string(hide_password=False)
    admin_dsn = admin_url.render_as_string(hide_password=False)
    options = {"connect_timeout": 10}
    if admin_url.host not in {"localhost", "127.0.0.1", "::1"}:
        options["sslmode"] = "require"
    temp = args.output.with_name(args.output.name + ".tmp")
    if temp.exists():
        raise SystemExit("Temporary output already exists")
    fd = os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        with os.fdopen(fd, "w") as stream:
            stream.write(f"IMS_RUNTIME_DATABASE_URL={runtime_dsn}\n")
        with psycopg.connect(admin_dsn, **options) as connection, connection.cursor() as cursor:
            cursor.execute(
                sql.SQL("ALTER ROLE ims_runtime PASSWORD {}").format(
                    sql.Literal(password)
                )
            )
        with psycopg.connect(runtime_dsn, **options) as connection, connection.cursor() as cursor:
            cursor.execute("SELECT current_user")
            if cursor.fetchone() != ("ims_runtime",):
                raise RuntimeError("Runtime login verification failed")
        os.replace(temp, args.output)
    except Exception:
        temp.unlink(missing_ok=True)
        raise
    print("ims_runtime login verified; private credential file created")


if __name__ == "__main__":
    run_guarded(main)
