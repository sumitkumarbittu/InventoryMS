"""Run Phase 05 browser journeys against an isolated migrated local database."""

import os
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
FRONTEND = ROOT / "frontend"


def main() -> int:
    raw = os.environ.get("IMS_TEST_DATABASE_URL")
    if not raw:
        raise RuntimeError("Set IMS_TEST_DATABASE_URL to disposable local PostgreSQL")
    admin = make_url(raw)
    if admin.host not in {"localhost", "127.0.0.1", "::1"}:
        raise RuntimeError("Browser tests require local PostgreSQL")
    name = f"ims_browser_{uuid.uuid4().hex}"
    admin_dsn = admin.set(drivername="postgresql").render_as_string(hide_password=False)
    test_dsn = admin.set(drivername="postgresql+psycopg", database=name).render_as_string(
        hide_password=False
    )
    with psycopg.connect(admin_dsn, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    server = None
    try:
        env = {
            **os.environ,
            "IMS_ENVIRONMENT": "test",
            "IMS_DATABASE_URL": test_dsn,
            "IMS_READ_TOKEN": "phase05-reader-fixture",
            "IMS_WRITE_TOKEN": "phase05-writer-fixture",
            "IMS_API_PROXY_TARGET": "http://127.0.0.1:8105",
            "IMS_E2E_REAL": "1",
        }
        migration = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=ROOT,
            env=env,
            capture_output=True,
            check=False,
        )
        if migration.returncode:
            raise RuntimeError("Phase 05 disposable database migration failed")
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8105"],
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(100):
            if server.poll() is not None:
                raise RuntimeError("Phase 05 test API exited before becoming ready")
            try:
                with urlopen("http://127.0.0.1:8105/api/v1/ready", timeout=1) as response:
                    if response.status == 200:
                        break
            except (URLError, TimeoutError):
                time.sleep(0.1)
        else:
            raise RuntimeError("Phase 05 test API did not become ready")
        result = subprocess.run(
            ["npm", "exec", "--", "playwright", "test", "e2e/operations.spec.ts"],
            cwd=FRONTEND,
            env=env,
            check=False,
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
        with psycopg.connect(admin_dsn, autocommit=True) as connection:
            connection.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


if __name__ == "__main__":
    sys.exit(main())
