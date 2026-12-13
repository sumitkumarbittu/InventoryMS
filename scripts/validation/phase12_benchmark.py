"""Measure local G12 API and SQL latency with a disposable migrated database.

Requires IMS_TEST_DATABASE_URL for local PostgreSQL. Output contains no tokens or DSNs.
"""

import hashlib
import json
import math
import os
import platform
import secrets
import shutil
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url

from scripts.validation.phase04_demo import seed

ROOT = Path(__file__).resolve().parents[2]
BASE = "http://127.0.0.1:8112"


def summarize(samples: list[float]) -> dict[str, float | int]:
    ordered = sorted(samples)
    return {"n": len(ordered), "p50_ms": round(ordered[math.ceil(.50 * len(ordered)) - 1], 3),
            "p95_ms": round(ordered[math.ceil(.95 * len(ordered)) - 1], 3),
            "max_ms": round(ordered[-1], 3)}


def request(path: str, token: str, body: dict[str, str] | None = None) -> tuple[float, int]:
    payload = json.dumps(body).encode() if body is not None else None
    req = Request(BASE + path, data=payload, headers={"Authorization": f"Bearer {token}",
                  "Content-Type": "application/json"}, method="POST" if body else "GET")
    start = time.perf_counter_ns()
    try:
        with urlopen(req, timeout=15) as response:
            response.read()
            code = response.status
    except HTTPError as exc:
        exc.read()
        code = exc.code
    except (URLError, TimeoutError):
        code = 0
    return (time.perf_counter_ns() - start) / 1e6, code


def main() -> None:
    raw = os.environ.get("IMS_TEST_DATABASE_URL", "")
    admin = make_url(raw)
    if admin.host not in {"localhost", "127.0.0.1", "::1"}:
        raise SystemExit("Benchmark requires a local disposable PostgreSQL instance")
    name = f"ims_demo_bench_{uuid.uuid4().hex}"
    admin_dsn = admin.set(drivername="postgresql").render_as_string(hide_password=False)
    dsn = admin.set(drivername="postgresql+psycopg", database=name).render_as_string(hide_password=False)
    with psycopg.connect(admin_dsn, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    server = None
    try:
        env = {**os.environ, "IMS_ENVIRONMENT": "test", "IMS_DATABASE_URL": dsn}
        subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT,
                       env=env, capture_output=True, check=True)
        tokens = []
        with psycopg.connect(admin.set(drivername="postgresql", database=name).render_as_string(
                hide_password=False)) as connection:
            fixture = seed(connection)
            for index in range(10):
                token = secrets.token_urlsafe(48)
                user_id = connection.execute("""
                    INSERT INTO ims.app_users (subject, role) VALUES (%s, 'writer') RETURNING user_id
                """, (f"benchmark-writer-{index}",)).fetchone()[0]
                connection.execute("""
                    INSERT INTO ims.access_tokens (user_id, token_hash, expires_at)
                    VALUES (%s, %s, now() + interval '1 hour')
                """, (user_id, hashlib.sha256(token.encode()).digest()))
                tokens.append(token)
            version = connection.execute("SELECT version_num FROM alembic_version").fetchone()[0]
            db_bytes = connection.execute("SELECT pg_database_size(current_database())").fetchone()[0]
            postgres_version = connection.execute("SHOW server_version").fetchone()[0]
        server = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.app.main:app",
                                   "--host", "127.0.0.1", "--port", "8112"], cwd=ROOT,
                                  env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cold_start = time.perf_counter_ns()
        for _ in range(150):
            try:
                with urlopen(BASE + "/api/v1/ready", timeout=1):
                    break
            except (URLError, TimeoutError):
                time.sleep(.1)
        else:
            raise RuntimeError("Local API did not start")
        startup_ms = (time.perf_counter_ns() - cold_start) / 1e6
        read_path = "/api/v1/vendors?limit=25"
        search_path = "/api/v1/vendors?limit=25&search=Trade"
        cold_read, _ = request(read_path, tokens[0])
        for _ in range(5):
            request(read_path, tokens[0])
        reads = [request(read_path, tokens[0])[0] for _ in range(100)]
        searches = [request(search_path, tokens[0])[0] for _ in range(100)]
        writes = []
        write_statuses = []
        for index in range(100):
            duration, status = request("/api/v1/vendors", tokens[0],
                                       {"name": f"[DEMO] Bench vendor {index}"})
            writes.append(duration)
            write_statuses.append(status)
        with psycopg.connect(dsn.replace("postgresql+psycopg", "postgresql")) as connection:
            sql_samples = []
            for _ in range(105):
                started = time.perf_counter_ns()
                connection.execute("SELECT count(*) FROM ims.products").fetchone()
                sql_samples.append((time.perf_counter_ns() - started) / 1e6)
        barrier = threading.Barrier(10)
        def user_cycle(pair: tuple[int, str]) -> list[tuple[float, int]]:
            index, token = pair
            barrier.wait(timeout=15)
            result = []
            for cycle in range(50):
                result.append(request(read_path, token))
                result.append(request("/api/v1/vendors", token,
                              {"name": f"[DEMO] Concurrent vendor {index}-{cycle}"}))
            return result
        with ThreadPoolExecutor(max_workers=10) as pool:
            concurrent = [result for group in pool.map(user_cycle, enumerate(tokens)) for result in group]
        unexpected = sum(status not in {200, 201} for _, status in concurrent)
        raw_samples = {"api_read_warm_ms": reads, "api_write_warm_ms": writes,
                       "api_write_statuses": write_statuses,
                       "api_search_warm_ms": searches, "sql_query_warm_ms": sql_samples,
                       "concurrent": [{"duration_ms": duration, "status": status}
                                      for duration, status in concurrent]}
        raw_bytes = (json.dumps(raw_samples, sort_keys=True, separators=(",", ":")) + "\n").encode()
        evidence_dir = ROOT / ".ims-dek" / "local-review"
        evidence_dir.mkdir(parents=True, exist_ok=True)
        raw_path = evidence_dir / "G12-local-benchmark-raw.json"
        raw_path.write_bytes(raw_bytes)
        output = {"environment": "local_disposable", "commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "host": platform.platform(), "python": platform.python_version(),
            "node": subprocess.check_output(["node", "--version"], text=True).strip(),
            "postgres": postgres_version,
            "command": "PYTHONPATH=. IMS_TEST_DATABASE_URL=<local-disposable-admin> .venv/bin/python scripts/validation/phase12_benchmark.py",
            "database_revision": version, "fixture_counts": fixture,
            "free_disk_bytes_before_output": shutil.disk_usage(ROOT).free,
            "raw_samples_sha256": hashlib.sha256(raw_bytes).hexdigest(),
            "database_bytes_before_requests": db_bytes, "startup_cold_ms": round(startup_ms, 3),
            "api_read_cold_ms": round(cold_read, 3), "api_read_warm": summarize(reads),
            "api_write_warm": summarize(writes), "api_search_warm": summarize(searches),
            "sql_query_warm": summarize(sql_samples[5:]),
            "api_write_unexpected_statuses": sum(status != 201 for status in write_statuses),
            "concurrent_users": 10, "concurrent_requests": len(concurrent),
            "concurrent_latency": summarize([duration for duration, _ in concurrent]),
            "unexpected_errors": unexpected, "unexpected_error_rate": unexpected / len(concurrent)}
        print(json.dumps(output, indent=2))
    finally:
        if server:
            server.terminate()
            server.wait(timeout=10)
        with psycopg.connect(admin_dsn, autocommit=True) as connection:
            connection.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


if __name__ == "__main__":
    main()
