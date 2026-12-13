"""Run owner-authorized, exact-ID-cleaned API benchmarks in InventoryMS Sandbox.

Raw manifests stay ignored under .ims-dek/local-review. Never print credentials,
bearer tokens, token hashes, connection strings, or unredacted server errors.
"""

import hashlib
import json
import math
import os
import secrets
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from threading import Barrier
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url

from scripts.validation.phase12_benchmark import ROOT

PROJECT_REF = "abzyawwkisoypuwmdauj"
REVISION = "0007_product_write_columns"
BASE = "http://127.0.0.1:8114"
REVIEW = ROOT / ".ims-dek/local-review"
GUARDED_TABLES = ("vendors", "app_users", "access_tokens", "audit_events",
                  "products", "orders", "shipments")


def environment_value(filename: str, key: str) -> str:
    path = ROOT / "backend" / filename
    values = dict(line.split("=", 1) for line in path.read_text().splitlines()
                  if line.startswith("IMS_") and "=" in line)
    return values[key].strip()


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    return round(ordered[math.ceil(len(ordered) * fraction) - 1], 3)


def summary(samples: list[tuple[float, int]], elapsed: float, expected: int) -> dict[str, float | int]:
    durations = [value for value, _ in samples]
    return {"samples": len(samples), "p50_ms": percentile(durations, .5),
            "p95_ms": percentile(durations, .95), "p99_ms": percentile(durations, .99),
            "max_ms": round(max(durations), 3),
            "throughput_rps": round(len(samples) / elapsed, 3),
            "unexpected_errors": sum(status != expected for _, status in samples)}


def request(path: str, token: str, *, method: str = "GET", body: dict[str, str] | None = None
            ) -> tuple[float, int, dict[str, object]]:
    payload = json.dumps(body).encode() if body is not None else None
    req = Request(BASE + path, data=payload, method=method,
                  headers={"Authorization": f"Bearer {token}",
                           "Content-Type": "application/json"})
    started = time.perf_counter()
    try:
        with urlopen(req, timeout=20) as response:
            content = response.read()
            status = response.status
    except HTTPError as exc:
        content = exc.read()
        status = exc.code
    except (URLError, TimeoutError):
        content = b""
        status = 0
    try:
        result = json.loads(content) if content else {}
    except json.JSONDecodeError:
        result = {}
    return (time.perf_counter() - started) * 1000, status, result


def counts(connection: psycopg.Connection[object]) -> dict[str, int]:
    return {table: connection.execute(sql.SQL("SELECT count(*) FROM ims.{}").format(
        sql.Identifier(table))).fetchone()[0] for table in GUARDED_TABLES}


def save_private(path: Path, data: object) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    content = (json.dumps(data, sort_keys=True, default=str, indent=2) + "\n").encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(content)
    path.chmod(0o600)
    return hashlib.sha256(content).hexdigest()


def cleanup(dsn: str, run_prefix: str, users: list[int], tokens: list[int],
            vendors: list[int], baseline: dict[str, int], run_dir: Path) -> dict[str, object]:
    if len(users) != 10 or len(tokens) != 10 or len(vendors) > 10:
        raise RuntimeError("Fixture IDs incomplete; cleanup requires manual reconciliation")
    with psycopg.connect(dsn) as connection:  # noqa: SIM117
        with connection.transaction():
            user_rows = connection.execute(
                "SELECT user_id, subject, role FROM ims.app_users WHERE user_id = ANY(%s)",
                (users,)).fetchall()
            vendor_rows = connection.execute(
                "SELECT vendor_id, name FROM ims.vendors WHERE vendor_id = ANY(%s)",
                (vendors,)).fetchall()
            token_rows = connection.execute(
                "SELECT token_id, user_id, encode(token_hash, 'hex') "
                "FROM ims.access_tokens WHERE token_id = ANY(%s)",
                (tokens,)).fetchall()
            event_rows = connection.execute(
                "SELECT event_id, user_id, actor_subject, action, resource_id "
                "FROM ims.audit_events WHERE user_id = ANY(%s)", (users,)).fetchall()
            if ({row[0] for row in user_rows} != set(users) or
                {row[0] for row in vendor_rows} != set(vendors) or
                {row[0] for row in token_rows} != set(tokens) or
                any(row[1] not in users for row in token_rows) or
                any(not row[1].startswith(run_prefix) or row[2] != "writer"
                    for row in user_rows) or
                any(not row[1].startswith(run_prefix) for row in vendor_rows) or
                any(row[1] not in users or not row[2].startswith(run_prefix)
                    or row[4] not in vendors for row in event_rows)):
                raise RuntimeError("Fixture identity mismatch; cleanup rolled back")
            for table in ("products", "orders", "shipments"):
                referenced = connection.execute(sql.SQL(
                    "SELECT count(*) FROM ims.{} WHERE vendor_id = ANY(%s)"
                ).format(sql.Identifier(table)), (vendors,)).fetchone()[0]
                if referenced:
                    raise RuntimeError("Fixture vendor has external references; cleanup rolled back")
            event_ids = [row[0] for row in event_rows]
            backup = {"run_prefix": run_prefix, "users": user_rows, "tokens": token_rows,
                      "vendors": vendor_rows, "audit_events": event_rows,
                      "note": "Token hashes are retained only in this mode-0600 ignored local backup; plaintext credentials are absent"}
            backup_sha = save_private(run_dir / "fixture-before-cleanup.json", backup)
            for table, key, ids in (("audit_events", "event_id", event_ids),
                                    ("access_tokens", "token_id", tokens),
                                    ("vendors", "vendor_id", vendors),
                                    ("app_users", "user_id", users)):
                deleted = connection.execute(sql.SQL(
                    "DELETE FROM ims.{} WHERE {} = ANY(%s) RETURNING {}"
                ).format(sql.Identifier(table), sql.Identifier(key), sql.Identifier(key)),
                    (ids,)).fetchall()
                if {row[0] for row in deleted} != set(ids):
                    raise RuntimeError("Exact-ID cleanup count mismatch; transaction rolled back")
            if counts(connection) != baseline:
                raise RuntimeError("Baseline row counts differ after cleanup; transaction rolled back")
    with psycopg.connect(dsn) as connection:
        after = counts(connection)
        residual = connection.execute(
            "SELECT count(*) FROM ims.app_users WHERE subject LIKE %s",
            (run_prefix + "%",)).fetchone()[0] + connection.execute(
            "SELECT count(*) FROM ims.vendors WHERE name LIKE %s",
            (run_prefix + "%",)).fetchone()[0]
        size = connection.execute("SELECT pg_database_size(current_database())").fetchone()[0]
    if after != baseline or residual:
        raise RuntimeError("Post-cleanup readback failed")
    return {"user_ids": users, "token_ids": tokens, "vendor_ids": vendors,
            "audit_event_ids": event_ids, "backup_sha256": backup_sha,
            "baseline_counts": baseline, "after_counts": after,
            "residual_prefixed_rows": residual, "database_bytes_after": size}


def main() -> None:
    runtime = environment_value("runtime.env", "IMS_RUNTIME_DATABASE_URL")
    admin = environment_value("sandbox.env", "IMS_DATABASE_URL")
    runtime_url, admin_url = make_url(runtime), make_url(admin)
    expected_host = f"db.{PROJECT_REF}.supabase.co"
    direct = (runtime_url.host == admin_url.host == expected_host and
              runtime_url.username == "ims_runtime" and admin_url.username == "postgres" and
              runtime_url.port == admin_url.port == 5432)
    session_pooler = (
        runtime_url.host == admin_url.host == "aws-1-ap-south-1.pooler.supabase.com" and
        runtime_url.port == admin_url.port == 5432 and
        runtime_url.username == f"ims_runtime.{PROJECT_REF}" and
        admin_url.username == f"postgres.{PROJECT_REF}"
    )
    if (not (direct or session_pooler) or runtime_url.database != "postgres" or
        admin_url.database != "postgres"):
        raise RuntimeError("Target is not the approved InventoryMS Sandbox")
    runtime_psycopg = runtime_url.set(drivername="postgresql").render_as_string(
        hide_password=False)
    admin_psycopg = admin_url.set(drivername="postgresql").render_as_string(
        hide_password=False)
    run = uuid.uuid4().hex
    prefix = f"g12-perf-{run}-"
    run_dir = REVIEW / f"G12-cloud-write-{run}"
    users: list[int] = []
    tokens: list[int] = []
    vendors: list[int] = []
    plaintext: list[str] = []
    server: subprocess.Popen[bytes] | None = None
    cleanup_result: dict[str, object] | None = None
    with psycopg.connect(admin_psycopg) as connection:
        revision = connection.execute("SELECT version_num FROM alembic_version").fetchone()[0]
        baseline = counts(connection)
        size_before = connection.execute("SELECT pg_database_size(current_database())").fetchone()[0]
        if revision != REVISION or any(baseline.values()) or size_before >= 300 * 1024**2:
            raise RuntimeError("Sandbox revision, empty fixture baseline, or storage guard failed")
    with psycopg.connect(runtime_psycopg) as connection:
        if connection.execute("SELECT current_user").fetchone()[0] != "ims_runtime":
            raise RuntimeError("API runtime is not least-privilege ims_runtime")
    baseline_sha = save_private(run_dir / "baseline.json",
                                {"project_ref": PROJECT_REF, "revision": revision,
                                 "counts": baseline, "database_bytes": size_before,
                                 "captured_at": datetime.now().astimezone().isoformat()})
    try:
        with psycopg.connect(admin_psycopg) as connection:  # noqa: SIM117
            with connection.transaction():
                for index in range(10):
                    subject = f"{prefix}{index}"
                    token = secrets.token_urlsafe(48)
                    user_id = connection.execute(
                        "INSERT INTO ims.app_users (subject, role) VALUES (%s, 'writer') "
                        "RETURNING user_id", (subject,)).fetchone()[0]
                    token_id = connection.execute(
                        "INSERT INTO ims.access_tokens (user_id, token_hash, expires_at) "
                        "VALUES (%s, %s, now() + interval '2 hours') RETURNING token_id",
                        (user_id, hashlib.sha256(token.encode()).digest())).fetchone()[0]
                    users.append(user_id)
                    tokens.append(token_id)
                    plaintext.append(token)
        env = {**os.environ, "IMS_ENVIRONMENT": "production",
               "IMS_RUNTIME_DATABASE_URL": runtime, "IMS_SECRET_KEY": secrets.token_urlsafe(48)}
        for key in ("IMS_DATABASE_URL", "IMS_READ_TOKEN", "IMS_WRITE_TOKEN"):
            env.pop(key, None)
        server = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.app.main:app",
                                   "--host", "127.0.0.1", "--port", "8114"],
                                  cwd=ROOT, env=env, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL)
        for _ in range(150):
            if server.poll() is not None:
                raise RuntimeError("Cloud-connected API exited before readiness")
            try:
                with urlopen(BASE + "/api/v1/ready", timeout=1) as response:
                    if response.status == 200:
                        break
            except (URLError, TimeoutError):
                time.sleep(.1)
        else:
            raise RuntimeError("Cloud-connected API did not become ready")
        cold = request("/api/v1/vendors?page_size=25", plaintext[0])
        if cold[1] != 200:
            raise RuntimeError("Authenticated cold read failed")
        for index, token in enumerate(plaintext):
            _, status, data = request("/api/v1/vendors", token, method="POST",
                                      body={"name": f"{prefix}{index}"})
            if status != 201:
                raise RuntimeError("Synthetic vendor creation failed; fixture retained for review")
            vendors.append(int(data["data"]["vendor_id"]))
        read_path = "/api/v1/vendors?page_size=25"
        search_path = f"/api/v1/vendors?page_size=25&q={prefix}"
        def timed_series(path: str, token: str, method: str = "GET",
                         body: dict[str, str] | None = None) -> tuple[list[tuple[float, int]], float]:
            for _ in range(5):
                request(path, token, method=method, body=body)
            started = time.perf_counter()
            samples = [request(path, token, method=method, body=body)[:2] for _ in range(100)]
            return samples, time.perf_counter() - started
        reads, read_elapsed = timed_series(read_path, plaintext[0])
        searches, search_elapsed = timed_series(search_path, plaintext[0])
        writes, write_elapsed = timed_series(
            f"/api/v1/vendors/{vendors[0]}", plaintext[0], "PUT",
            {"name": f"{prefix}0-measured"})
        barrier = Barrier(10)
        def user_cycle(index: int) -> list[tuple[float, int]]:
            token = plaintext[index]
            vendor_id = vendors[index]
            barrier.wait(timeout=30)
            samples: list[tuple[float, int]] = []
            for cycle in range(50):
                samples.append(request(read_path, token)[:2])
                samples.append(request(f"/api/v1/vendors/{vendor_id}", token,
                                       method="PUT", body={"name": f"{prefix}{index}-{cycle}"})[:2])
            return samples
        started = time.perf_counter()
        with ThreadPoolExecutor(max_workers=10) as pool:
            concurrent = [sample for group in pool.map(user_cycle, range(10)) for sample in group]
        concurrent_elapsed = time.perf_counter() - started
        raw = {"cold_read_ms": cold[0], "warmup_calls_per_operation": 5,
               "read": reads, "search": searches, "write": writes,
               "concurrent": concurrent}
        raw_sha = save_private(run_dir / "timings.json", raw)
        result = {"environment": "local_fastapi_to_inventoryms_sandbox",
                  "project_ref": PROJECT_REF, "revision": revision,
                  "runtime_role": "ims_runtime", "connection_path": (
                      "session_pooler" if session_pooler else "direct"), "run_id": run,
                  "baseline_sha256": baseline_sha, "raw_samples_sha256": raw_sha,
                  "database_bytes_before": size_before,
                  "cold_read_ms": round(cold[0], 3),
                  "read": summary(reads, read_elapsed, 200),
                  "search": summary(searches, search_elapsed, 200),
                  "write": summary(writes, write_elapsed, 200),
                  "concurrent_users": 10,
                  "concurrent": summary(concurrent, concurrent_elapsed, 200),
                  "concurrent_expected_write_status": 200,
                  "concurrent_requests": len(concurrent)}
        result_sha = save_private(run_dir / "aggregate.json", result)
        cleanup_result = cleanup(admin_psycopg, prefix, users, tokens, vendors, baseline, run_dir)
        cleanup_sha = save_private(run_dir / "cleanup.json", cleanup_result)
        result.update({"aggregate_sha256": result_sha, "cleanup_sha256": cleanup_sha,
                       "database_bytes_after_cleanup": cleanup_result["database_bytes_after"],
                       "cleanup_verified": True,
                       "fixture_ids_manifest": str((run_dir / "cleanup.json").relative_to(ROOT))})
        print(json.dumps(result, indent=2))
    finally:
        if server:
            server.terminate()
            server.wait(timeout=10)
        if cleanup_result is None and len(users) == len(tokens) == 10:
            try:
                with psycopg.connect(admin_psycopg) as connection:
                    discovered = connection.execute(
                        "SELECT vendor_id, name FROM ims.vendors WHERE name LIKE %s",
                        (prefix + "%",)).fetchall()
                expected_names = {f"{prefix}{index}" for index in range(10)}
                if (len(discovered) > 10 or
                    any(not any(name == original or name.startswith(original + "-")
                            for original in expected_names) for _, name in discovered) or
                    not set(vendors).issubset({row[0] for row in discovered})):
                    raise RuntimeError("Ambiguous fixture rows")
                recovered_ids = [row[0] for row in discovered]
                cleanup_result = cleanup(admin_psycopg, prefix, users, tokens, recovered_ids,
                                         baseline, run_dir)
                save_private(run_dir / "cleanup-after-error.json", cleanup_result)
                print("Exact-ID fixture cleanup verified after benchmark error", file=sys.stderr)
            except (psycopg.Error, RuntimeError):
                print("Cloud fixture requires exact-ID reconciliation; no broad cleanup attempted",
                      file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # noqa: BLE001
        # Driver exceptions may embed a connection URL. Never echo their text.
        print(f"Cloud benchmark aborted ({type(error).__name__}); no credentials printed",
              file=sys.stderr)
        raise SystemExit(1) from None
