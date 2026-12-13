"""Run a real React/FastAPI browser journey with local or sandbox PostgreSQL."""

import argparse
import os
import secrets
import subprocess
import sys
import time
import uuid
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.app.passwords import new_password
from scripts.security.manage_users import manage_account


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--remote", action="store_true")
    args = parser.parse_args()
    admin_dsn = None
    name = None
    if args.remote:
        raise RuntimeError("Use phase13_smoke.py for remote HTTPS sign-in")

    else:
        raw = os.environ.get("IMS_TEST_DATABASE_URL")
        if not raw:
            raise RuntimeError("Local browser check requires IMS_TEST_DATABASE_URL")
        admin = make_url(raw)
        if admin.host not in {"localhost", "127.0.0.1", "::1"}:
            raise RuntimeError("Local browser check requires disposable local PostgreSQL")
        name = f"ims_cutover_{uuid.uuid4().hex}"
        admin_dsn = admin.set(drivername="postgresql").render_as_string(hide_password=False)
        test_dsn = admin.set(drivername="postgresql+psycopg", database=name).render_as_string(
            hide_password=False
        )
        with psycopg.connect(admin_dsn, autocommit=True) as connection:
            connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    server = None
    try:
        env = os.environ.copy()
        env.update(
            IMS_ENVIRONMENT="test",
            IMS_SECRET_KEY=secrets.token_urlsafe(32),
            IMS_API_PROXY_TARGET="http://127.0.0.1:8103",
            IMS_E2E_REAL="1",
        )
        env.pop("IMS_READ_TOKEN", None)
        env.pop("IMS_WRITE_TOKEN", None)
        env["IMS_DATABASE_URL"] = test_dsn
        env.pop("IMS_RUNTIME_DATABASE_URL", None)
        migration = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=ROOT, env=env, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, check=False,
        )
        if migration.returncode:
            raise RuntimeError("Disposable G03 database migration failed")
        env["IMS_E2E_USER_ID"] = "browser-reader"
        env["IMS_E2E_PASSWORD"] = secrets.token_urlsafe(24)
        with psycopg.connect(admin.set(drivername="postgresql", database=name).render_as_string(
            hide_password=False
        )) as connection:
            manage_account(connection, env["IMS_E2E_USER_ID"], "reader",
                           new_password(env["IMS_E2E_PASSWORD"]))
        env["PORT"] = "8103"
        server = subprocess.Popen(
            [str(ROOT / "start.sh")], cwd=ROOT, env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        for _ in range(100):
            if server.poll() is not None:
                raise RuntimeError("FastAPI launcher exited before readiness")
            try:
                with urlopen("http://127.0.0.1:8103/api/v1/ready", timeout=1) as response:
                    if response.status == 200:
                        break
            except (URLError, TimeoutError):
                time.sleep(0.1)
        else:
            raise RuntimeError("FastAPI did not become ready")
        result = subprocess.run(
            ["npm", "exec", "--", "playwright", "test", "e2e/cutover.spec.ts"],
            cwd=ROOT / "frontend", env=env, check=False,
        )
        return result.returncode
    finally:
        if server is not None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
        if admin_dsn and name:
            with psycopg.connect(admin_dsn, autocommit=True) as connection:
                connection.execute(
                    sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name))
                )


if __name__ == "__main__":
    sys.exit(main())
