"""Capture current shell against existing, isolated synthetic local records."""

import hashlib
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

import psycopg
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    raw = os.environ.get("IMS_DEMO_DATABASE_URL", "")
    url = make_url(raw)
    if url.host not in {"localhost", "127.0.0.1", "::1"} or not url.database.startswith("ims_demo_"):
        raise RuntimeError("Current visual review requires an isolated local ims_demo_* database")
    dsn = url.set(drivername="postgresql").render_as_string(hide_password=False)
    token = secrets.token_urlsafe(48)
    with psycopg.connect(dsn) as connection:
        assert connection.execute("SELECT count(*) FROM ims.products").fetchone()[0] == 50
        user_id = connection.execute("""
            INSERT INTO ims.app_users (subject, role) VALUES ('browser-review-reader', 'reader')
            ON CONFLICT (subject) DO UPDATE SET role = 'reader' RETURNING user_id
        """).fetchone()[0]
        connection.execute("""
            INSERT INTO ims.access_tokens (user_id, token_hash, expires_at)
            VALUES (%s, %s, now() + interval '1 day')
        """, (user_id, hashlib.sha256(token.encode()).digest()))
    backend_env = {**os.environ, "IMS_ENVIRONMENT": "development", "IMS_DATABASE_URL": dsn}
    for key in ("IMS_RUNTIME_DATABASE_URL", "IMS_READ_TOKEN", "IMS_WRITE_TOKEN"):
        backend_env.pop(key, None)
    frontend_env = {**os.environ, "IMS_API_PROXY_TARGET": "http://127.0.0.1:8104",
                    "VITE_IMS_DEMO_MODE": "1"}
    backend = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.app.main:app",
         "--host", "127.0.0.1", "--port", "8104"],
        cwd=ROOT, env=backend_env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    frontend = subprocess.Popen(
        ["npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", "4174", "--strictPort"],
        cwd=ROOT / "frontend", env=frontend_env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        for url in ("http://127.0.0.1:8104/api/v1/ready", "http://127.0.0.1:4174"):
            for _ in range(100):
                if backend.poll() is not None or frontend.poll() is not None:
                    raise RuntimeError("Review server exited")
                try:
                    with urlopen(url, timeout=1) as response:
                        if response.status == 200:
                            break
                except (OSError, TimeoutError):
                    time.sleep(0.1)
            else:
                raise RuntimeError("Review server unavailable")
        result = subprocess.run(
            ["node", "scripts/review-identity.mjs"], cwd=ROOT / "frontend",
            env={**frontend_env, "IMS_REVIEW_READER_TOKEN": token}, check=False,
        )
        return result.returncode
    finally:
        for process in (frontend, backend):
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        with psycopg.connect(dsn) as connection:
            connection.execute("""
                UPDATE ims.access_tokens SET revoked_at = now()
                WHERE token_hash = %s AND revoked_at IS NULL
            """, (hashlib.sha256(token.encode()).digest(),))


if __name__ == "__main__":
    sys.exit(main())
