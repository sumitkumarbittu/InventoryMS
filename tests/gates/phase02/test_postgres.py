"""Phase 02 acceptance checks against disposable PostgreSQL databases."""
import os
import subprocess
import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psycopg
import pytest
from psycopg import sql
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url

from backend.db.budget import (
    REFUSE_BYTES,
    WARN_BYTES,
    database_bytes,
    import_budget_status,
)
from backend.db.reconcile import TABLES, count_differences, row_counts
from backend.db.stock import StockAdjustmentRejected, adjust_stock

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def database() -> Iterator[tuple[Engine, str]]:
    raw = os.environ.get("IMS_TEST_DATABASE_URL")
    assert raw, "Set IMS_TEST_DATABASE_URL to a disposable local PostgreSQL instance"
    admin = make_url(raw)
    assert admin.host in {"localhost", "127.0.0.1", "::1"}
    assert admin.drivername in {"postgresql", "postgresql+psycopg"}
    name = f"ims_gate_{uuid.uuid4().hex}"
    admin_dsn = admin.set(drivername="postgresql").render_as_string(hide_password=False)
    with psycopg.connect(admin_dsn, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    url = admin.set(drivername="postgresql+psycopg", database=name)
    dsn = url.render_as_string(hide_password=False)
    engine = create_engine(url)
    try:
        yield engine, dsn
    finally:
        engine.dispose()
        with psycopg.connect(admin_dsn, autocommit=True) as connection:
            connection.execute(
                sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name))
            )


def migrate(dsn: str, direction: str, target: str | None = None) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "IMS_DATABASE_URL": dsn}
    return subprocess.run(
        [str(ROOT / ".venv/bin/alembic") if (ROOT / ".venv/bin/alembic").exists()
         else "alembic", "-c", "alembic.ini", direction,
         target or ("head" if direction == "upgrade" else "base")],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )


def seed(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO ims.vendors (vendor_id, name) VALUES (1, 'Test')"))
        connection.execute(text("""
            INSERT INTO ims.warehouses (warehouse_id, name, location, capacity,
                                        current_utilization)
            VALUES (1, 'North', 'Lab', 100, 10)
        """))
        connection.execute(text("""
            INSERT INTO ims.products (product_id, name, unit_price, vendor_id)
            VALUES (1, 'Widget', 1.25, 1)
        """))
        connection.execute(text("""
            INSERT INTO ims.stock_levels (product_id, warehouse_id, current_stock,
                                          reserved_stock)
            VALUES (1, 1, 10, 2)
        """))


def test_empty_upgrade_schema_and_rollback(database: tuple[Engine, str]) -> None:
    engine, dsn = database
    assert migrate(dsn, "upgrade", "0002_private_schema_indexes").returncode == 0
    with engine.connect() as connection:
        assert row_counts(connection, "ims") == dict.fromkeys(TABLES, 0)
        assert connection.execute(text("""
            SELECT count(*) FROM information_schema.tables
            WHERE table_schema = 'ims' AND table_type = 'BASE TABLE'
        """)).scalar_one() == 11
        assert connection.execute(text("""
            SELECT count(*) FROM information_schema.views WHERE table_schema = 'ims'
        """)).scalar_one() == 2
        assert connection.execute(text("""
            SELECT count(*) FROM pg_constraint AS c
            WHERE c.contype = 'f' AND c.connamespace = 'ims'::regnamespace
              AND NOT EXISTS (
                  SELECT 1 FROM pg_index AS i
                  WHERE i.indrelid = c.conrelid AND i.indisvalid
                    AND i.indkey[0] = c.conkey[1]
              )
        """)).scalar_one() == 0
        assert connection.execute(text("""
            SELECT count(*) FROM pg_class AS c
            JOIN pg_namespace AS n ON n.oid = c.relnamespace
            WHERE n.nspname = 'ims' AND c.relkind = 'v'
              AND c.reloptions @> ARRAY['security_invoker=true']
        """)).scalar_one() == 2
        assert database_bytes(connection) > 0
    assert migrate(dsn, "downgrade").returncode == 0
    with engine.connect() as connection:
        assert connection.execute(text("""
            SELECT count(*) FROM information_schema.schemata WHERE schema_name = 'ims'
        """)).scalar_one() == 0
    assert migrate(dsn, "upgrade").returncode == 0
    # Password-session migration rejects automatic rollback to preserve credentials.
    # The failed downgrade also rolls back any earlier step in the same transaction.
    assert migrate(dsn, "downgrade").returncode != 0
    with engine.connect() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0009_demo_registration"


def test_populated_downgrade_refused_and_constraints(database: tuple[Engine, str]) -> None:
    engine, dsn = database
    assert migrate(dsn, "upgrade").returncode == 0
    seed(engine)
    assert migrate(dsn, "downgrade").returncode != 0
    with engine.connect() as connection:
        assert row_counts(connection, "ims")["products"] == 1
    with pytest.raises(Exception, match="ck_stock_reserved"), engine.begin() as connection:
        connection.execute(text("""
            UPDATE ims.stock_levels SET reserved_stock = 11
            WHERE product_id = 1 AND warehouse_id = 1
        """))
    with pytest.raises(Exception, match="ck_warehouses_utilization"), engine.begin() as connection:
        connection.execute(text("""
            UPDATE ims.warehouses SET current_utilization = 101 WHERE warehouse_id = 1
        """))
    with engine.connect() as connection:
        assert connection.execute(text("""
            SELECT current_stock, reserved_stock FROM ims.stock_levels
        """)).one() == (10, 2)


def test_concurrent_adjustments_are_atomic(database: tuple[Engine, str]) -> None:
    engine, dsn = database
    assert migrate(dsn, "upgrade").returncode == 0
    seed(engine)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(
            lambda _: adjust_stock(engine, product_id=1, warehouse_id=1, delta=-1,
                                   reason="gate test"),
            range(8),
        ))
    assert sorted(results) == list(range(2, 10))
    with pytest.raises(StockAdjustmentRejected):
        adjust_stock(engine, product_id=1, warehouse_id=1, delta=-1, reason="reject")
    with engine.connect() as connection:
        assert connection.execute(text("""
            SELECT current_stock, reserved_stock FROM ims.stock_levels
        """)).one() == (2, 2)
        assert connection.execute(text("""
            SELECT current_utilization FROM ims.warehouses
        """)).scalar_one() == 2
        assert connection.execute(text("SELECT count(*) FROM ims.stock_movements")).scalar_one() == 8


def test_reconciliation_and_budget(database: tuple[Engine, str]) -> None:
    engine, dsn = database
    assert migrate(dsn, "upgrade").returncode == 0
    seed(engine)
    with engine.connect() as connection:
        counts = row_counts(connection, "ims")
    assert counts["vendors"] == counts["products"] == counts["stock_levels"] == 1
    assert count_differences(counts, counts.copy()) == {}
    changed = counts.copy()
    changed["products"] = 2
    assert count_differences(counts, changed) == {"products": (1, 2)}
    assert import_budget_status(WARN_BYTES - 1) == "ok"
    assert import_budget_status(WARN_BYTES) == "warn"
    assert import_budget_status(REFUSE_BYTES - 1, 1) == "refuse"
    with pytest.raises(ValueError):
        import_budget_status(-1)
