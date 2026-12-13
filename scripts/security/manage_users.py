"""Administrator-only password provisioning and account disablement."""

import argparse
import os
import re
import sys
from getpass import getpass
from pathlib import Path

import psycopg
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.app.passwords import new_password
from scripts.security.redaction import run_guarded


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage InventoryMS user IDs and passwords")
    parser.add_argument("action", choices=("set-password", "disable"))
    parser.add_argument("--user-id", required=True)
    parser.add_argument("--role", choices=("reader", "writer"))
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.@+-]{0,119}", args.user_id):
        parser.error("Invalid user ID")
    raw = os.environ.get("IMS_DATABASE_URL")
    if not raw:
        parser.error("Set server-side IMS_DATABASE_URL to the migration administrator DSN")
    url = make_url(raw).set(drivername="postgresql")
    if url.username == "ims_runtime":
        parser.error("Provisioning requires migration administrator credentials")
    details = None
    if args.action == "set-password":
        password = getpass("Password: ")
        if password != getpass("Confirm password: "):
            parser.error("Passwords do not match")
        details = new_password(password)
    with psycopg.connect(url.render_as_string(hide_password=False)) as connection:
        manage_account(connection, args.user_id, args.role, details)
    print(f"{args.action} completed for {args.user_id}")


def manage_account(connection: psycopg.Connection, user_id: str, role: str | None,
                   credentials: tuple[bytes, bytes] | None) -> None:
    if credentials is not None and role is not None:
        connection.execute("""
            INSERT INTO ims.app_users (subject, role) VALUES (%s, %s)
            ON CONFLICT (subject) DO NOTHING
        """, (user_id, role))
    row = connection.execute("""
        SELECT user_id, role, disabled_at FROM ims.app_users WHERE subject = %s FOR UPDATE
    """, (user_id,)).fetchone()
    if row is None:
        raise ValueError("Unknown user ID. Supply --role to create a new account")
    account_id, current_role, disabled_at = row
    if credentials is not None:
        if disabled_at is not None or (role is not None and current_role != role):
            raise ValueError("Role changes or disabled-account reactivation require separate review")
        connection.execute("""
            INSERT INTO ims.password_credentials (user_id, salt, password_hash)
            VALUES (%s, %s, %s)
            ON CONFLICT (user_id) DO UPDATE SET salt = EXCLUDED.salt,
                password_hash = EXCLUDED.password_hash, failed_attempts = 0, retry_after = NULL
        """, (account_id, *credentials))
    else:
        connection.execute("UPDATE ims.app_users SET disabled_at = now() WHERE user_id = %s",
                           (account_id,))
    connection.execute("UPDATE ims.app_sessions SET revoked_at = now() WHERE user_id = %s AND revoked_at IS NULL",
                       (account_id,))


if __name__ == "__main__":
    run_guarded(main)
