"""Measure Supabase-connected reads and rolled-back runtime SQL writes.

The local test API uses a process-only reader token. It never provisions users or
persists benchmark rows in the InventoryMS Sandbox.
"""

import hashlib
import json
import os
import secrets
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import psycopg
from sqlalchemy.engine import make_url

from scripts.validation.phase12_benchmark import ROOT, summarize

BASE = "http://127.0.0.1:8113"


def runtime_url() -> str:
    path = ROOT / "backend/runtime.env"
    if not path.is_file():
        raise RuntimeError("Server-side runtime environment file unavailable")
    values = dict(line.split("=", 1) for line in path.read_text().splitlines()
                  if line.startswith("IMS_") and "=" in line)
    value = values.get("IMS_RUNTIME_DATABASE_URL", "").strip()
    if "ims_runtime:" not in value or "supabase.co" not in value:
        raise RuntimeError("Expected dedicated Supabase runtime connection")
    return value


def api_request(path: str, token: str) -> tuple[float, int]:
    request = Request(BASE + path, headers={"Authorization": f"Bearer {token}"})
    started = time.perf_counter_ns()
    try:
        with urlopen(request, timeout=15) as response:
            response.read()
            status = response.status
    except HTTPError as exc:
        exc.read()
        status = exc.code
    except (URLError, TimeoutError):
        status = 0
    return (time.perf_counter_ns() - started) / 1e6, status


def main() -> None:
    dsn = runtime_url()
    psycopg_dsn = make_url(dsn).set(drivername="postgresql").render_as_string(
        hide_password=False)
    with psycopg.connect(psycopg_dsn, connect_timeout=10, autocommit=True) as connection:
        role, before_count, database_bytes = connection.execute("""
            SELECT current_user, (SELECT count(*) FROM ims.vendors),
                   pg_database_size(current_database())
        """).fetchone()
        if role != "ims_runtime":
            raise RuntimeError("Connected user is not ims_runtime")
        for _ in range(5):
            connection.execute("SELECT count(*) FROM ims.products").fetchone()
        reads = []
        for _ in range(100):
            started = time.perf_counter_ns()
            connection.execute("SELECT count(*) FROM ims.products").fetchone()
            reads.append((time.perf_counter_ns() - started) / 1e6)
        writes = []
        for index in range(100):
            started = time.perf_counter_ns()
            connection.execute("BEGIN")
            try:
                connection.execute("INSERT INTO ims.vendors (name) VALUES (%s)",
                                   (f"[ROLLBACK] G12 latency {index}",))
            finally:
                connection.execute("ROLLBACK")
            writes.append((time.perf_counter_ns() - started) / 1e6)
        after_count = connection.execute("SELECT count(*) FROM ims.vendors").fetchone()[0]
        if before_count != after_count:
            raise RuntimeError("Cloud benchmark changed persistent vendor count")
    token = secrets.token_urlsafe(48)
    env = {**os.environ, "IMS_ENVIRONMENT": "test", "IMS_RUNTIME_DATABASE_URL": dsn,
           "IMS_DATABASE_URL": dsn, "IMS_READ_TOKEN": token}
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.app.main:app",
                               "--host", "127.0.0.1", "--port", "8113"],
                              cwd=ROOT, env=env, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL)
    try:
        for _ in range(150):
            if server.poll() is not None:
                raise RuntimeError("Cloud-connected local API exited before readiness")
            try:
                with urlopen(BASE + "/api/v1/ready", timeout=1) as response:
                    if response.status == 200:
                        break
            except (URLError, TimeoutError):
                time.sleep(.1)
        else:
            raise RuntimeError("Cloud-connected local API did not become ready")
        cold_read = api_request("/api/v1/vendors?page_size=25", token)
        for _ in range(5):
            api_request("/api/v1/vendors?page_size=25", token)
        api_reads = [api_request("/api/v1/vendors?page_size=25", token) for _ in range(100)]
        api_searches = [api_request("/api/v1/vendors?page_size=25&q=Trade", token)
                        for _ in range(100)]
        raw = {"sql_reads_ms": reads, "sql_rollback_writes_ms": writes,
               "api_read_ms": api_reads, "api_search_ms": api_searches}
        payload = (json.dumps(raw, sort_keys=True, separators=(",", ":")) + "\n").encode()
        output = ROOT / ".ims-dek/local-review/G12-supabase-benchmark-raw.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(payload)
        result = {"environment": "local_fastapi_to_supabase_sandbox", "role": role,
                  "persistent_vendor_count_before": before_count,
                  "persistent_vendor_count_after": after_count,
                  "database_bytes": database_bytes,
                  "api_read_cold": {"ms": round(cold_read[0], 3), "status": cold_read[1]},
                  "api_read_warm": summarize([x[0] for x in api_reads]),
                  "api_search_warm": summarize([x[0] for x in api_searches]),
                  "sql_read_warm": summarize(reads),
                  "sql_write_rollback": summarize(writes),
                  "unexpected_api_errors": sum(status != 200 for _, status in api_reads + api_searches),
                  "raw_samples_sha256": hashlib.sha256(payload).hexdigest(),
                  "note": "API writes were not run; SQL writes were rolled back. Test reader token existed only in the local process."}
        print(json.dumps(result, indent=2))
    finally:
        server.terminate()
        server.wait(timeout=10)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # noqa: BLE001
        print(f"Cloud read benchmark aborted ({type(error).__name__}); details suppressed",
              file=sys.stderr)
        raise SystemExit(1) from None
