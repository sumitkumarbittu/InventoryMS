"""Run Phase 05 browser journeys against an isolated migrated local database."""

import hashlib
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
FRONTEND = ROOT / "frontend"
sys.path.insert(0, str(ROOT))
from backend.app.passwords import new_password


def main() -> int:
    spec = os.environ.get("IMS_E2E_SPEC", "e2e/operations.spec.ts")
    if spec not in {"e2e/operations.spec.ts", "e2e/datasets.spec.ts", "e2e/predictive.spec.ts", "e2e/research.spec.ts", "e2e/ai-disabled.spec.ts", "e2e/insights.spec.ts", "e2e/performance.spec.ts", "e2e/accessibility.spec.ts", "e2e/final-visual.spec.ts"}:
        raise RuntimeError("Unsupported browser test specification")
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
        for subject, role in (("browser-reader", "reader"), ("browser-writer", "writer")):
            token = secrets.token_urlsafe(48)
            env[f"IMS_E2E_{role.upper()}_TOKEN"] = token
            with psycopg.connect(admin.set(drivername="postgresql", database=name).render_as_string(
                hide_password=False
            )) as connection:
                user_id = connection.execute(
                    "INSERT INTO ims.app_users (subject, role) VALUES (%s, %s) RETURNING user_id",
                    (subject, role),
                ).fetchone()[0]
                connection.execute("""
                    INSERT INTO ims.password_credentials (user_id, salt, password_hash)
                    VALUES (%s, %s, %s)
                """, (user_id, *new_password(token)))
                connection.execute("""
                    INSERT INTO ims.access_tokens (user_id, token_hash, expires_at)
                    VALUES (%s, %s, now() + interval '1 day')
                """, (user_id, hashlib.sha256(token.encode()).digest()))
        if spec == "e2e/insights.spec.ts":
            with psycopg.connect(admin.set(drivername="postgresql", database=name).render_as_string(
                hide_password=False
            )) as connection:
                supplier = connection.execute("INSERT INTO ims.vendors (name) VALUES ('Fixture supplier') RETURNING vendor_id").fetchone()[0]
                warehouse = connection.execute("""
                    INSERT INTO ims.warehouses (name, location, capacity)
                    VALUES ('Fixture warehouse', 'Isolated test', 100) RETURNING warehouse_id
                """).fetchone()[0]
                product = connection.execute("""
                    INSERT INTO ims.products (name, unit_price, unit_cost, cost_currency)
                    VALUES ('Fixture product', 2, 1, 'INR')
                    RETURNING product_id
                """).fetchone()[0]
                connection.execute("""
                    INSERT INTO ims.stock_levels (product_id, warehouse_id, current_stock)
                    VALUES (%s, %s, 1)
                """, (product, warehouse))
                connection.execute("""
                    INSERT INTO ims.sales_history (product_id, warehouse_id, sale_date, quantity_sold, unit_price, sale_currency)
                    SELECT %s, %s, current_date - d, 5, 2, 'INR' FROM generate_series(0, 6) d
                """, (product, warehouse))
                connection.execute("""
                    INSERT INTO ims.shipments
                      (type, warehouse_id, vendor_id, status, shipment_date, expected_delivery, actual_delivery)
                    VALUES ('inbound', %s, %s, 'delivered', current_date - 3, current_date - 1, current_date - 2)
                """, (warehouse, supplier))
        if spec in {"e2e/performance.spec.ts", "e2e/accessibility.spec.ts", "e2e/final-visual.spec.ts"}:
            from phase04_demo import seed
            with psycopg.connect(admin.set(drivername="postgresql", database=name).render_as_string(
                    hide_password=False)) as connection:
                seed(connection)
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
            ["npm", "exec", "--", "playwright", "test", spec],
            cwd=FRONTEND,
            env=env,
            check=False,
        )
        if result.returncode == 0 and spec == "e2e/operations.spec.ts":
            with psycopg.connect(admin.set(drivername="postgresql", database=name).render_as_string(
                hide_password=False
            )) as connection:
                actors = connection.execute("""
                    SELECT DISTINCT actor_subject FROM ims.audit_events
                """).fetchall()
            if actors != [("browser-writer",)]:
                raise RuntimeError("Phase 05 browser writes lack individual audit attribution")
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
