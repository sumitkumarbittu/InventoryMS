"""Exercise actual effective privileges through a dedicated PostgreSQL login."""

import os
import stat
import subprocess
import sys

import psycopg
import pytest
from psycopg import sql
from pydantic import ValidationError
from sqlalchemy.engine import make_url

from backend.app.settings import Settings
from backend.db.engine import make_engine
from tests.gates.phase02.test_postgres import ROOT, database, migrate  # noqa: F401


def test_production_uses_only_runtime_dsn() -> None:
    with pytest.raises(ValidationError, match="IMS_RUNTIME_DATABASE_URL"):
        Settings(
            environment="production",
            database_url="postgresql://postgres:admin@localhost/test",
            secret_key="secret",
        )
    settings = Settings(
        environment="production",
        database_url="postgresql://postgres:admin@localhost/test",
        runtime_database_url="postgresql://ims_runtime:runtime@localhost/test",
        secret_key="secret",
    )
    engine = make_engine(settings)
    try:
        assert engine.url.username == "ims_runtime"
    finally:
        engine.dispose()
    with pytest.raises(ValueError, match="ims_runtime"):
        make_engine(
            settings.model_copy(update={"runtime_database_url": settings.database_url})
        )


def test_runtime_login_and_denied_operations(database, tmp_path) -> None:  # noqa: F811
    _, migration_dsn = database
    assert migrate(migration_dsn, "upgrade").returncode == 0
    admin_dsn = make_url(migration_dsn).set(drivername="postgresql").render_as_string(
        hide_password=False
    )
    grant_sql = (ROOT / "backend/db/runtime_permissions.sql").read_text()
    rollback_sql = (ROOT / "backend/db/runtime_permissions_rollback.sql").read_text()
    identity_upgrade = (ROOT / "backend/db/identity_permissions_upgrade.sql").read_text()
    identity_rollback = (ROOT / "backend/db/identity_permissions_rollback.sql").read_text()
    alert_rollback = (ROOT / "backend/db/predictive_alerts_permissions_rollback.sql").read_text()
    with psycopg.connect(admin_dsn, autocommit=True) as admin:
        for api_role in ("anon", "authenticated", "service_role"):
            admin.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(sql.Identifier(api_role)))
        admin.execute(
            "GRANT ALL ON TABLE public.alembic_version TO anon, authenticated, service_role"
        )
        admin.execute(grant_sql)
    credential_file = tmp_path / "runtime.env"
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/security/provision_runtime.py"),
         "--output", str(credential_file)],
        cwd=ROOT,
        env={**os.environ, "IMS_DATABASE_URL": admin_dsn},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert stat.S_IMODE(credential_file.stat().st_mode) == 0o600
    runtime_dsn = credential_file.read_text().strip().split("=", 1)[1]
    try:
        with psycopg.connect(runtime_dsn, autocommit=True) as runtime:
            assert runtime.execute("SELECT current_user").fetchone() == ("ims_runtime",)
            assert runtime.execute("SELECT count(*) FROM ims.products").fetchone() == (0,)
            product_id = runtime.execute("""
                INSERT INTO ims.products (name, unit_price) VALUES ('Runtime product', 2)
                RETURNING product_id
            """).fetchone()[0]
            assert runtime.execute("""
                UPDATE ims.products SET name = 'Edited product', updated_at = now()
                WHERE product_id = %s RETURNING name
            """, (product_id,)).fetchone() == ('Edited product',)
            for forbidden_product_write in (
                "UPDATE ims.products SET unit_cost = 1 WHERE false",
                "INSERT INTO ims.products (name, unit_price, unit_cost) VALUES ('Denied', 1, 1)",
            ):
                with pytest.raises(psycopg.Error):
                    runtime.execute(forbidden_product_write)
            assert runtime.execute("SELECT count(*) FROM ims.low_stock_products").fetchone() == (0,)
            assert runtime.execute("SELECT count(*) FROM ims.app_users").fetchone() == (0,)
            assert runtime.execute("SELECT count(*) FROM ims.app_sessions").fetchone() == (0,)
            assert runtime.execute("SELECT count(*) FROM ims.password_credentials").fetchone() == (0,)
            assert runtime.execute("SELECT count(*) FROM ims.predictive_alerts").fetchone() == (0,)
            runtime.execute(
                "INSERT INTO ims.audit_events (actor_subject, action) VALUES ('test-writer', 'test.create')"
            )
            assert runtime.execute(
                "INSERT INTO ims.vendors (name) VALUES ('Test') RETURNING vendor_id"
            ).fetchone()[0] > 0
            for denied in (
                "SELECT * FROM ims.stock_movements",
                "SELECT * FROM ims.audit_events",
                "SELECT * FROM ims.access_tokens",
                "UPDATE ims.password_credentials SET password_hash = decode(repeat('aa', 32), 'hex')",
                "UPDATE ims.app_sessions SET user_id = 1",
                "INSERT INTO ims.app_users (subject, role) VALUES ('attacker', 'writer')",
                "UPDATE ims.app_users SET role = 'writer'",
                "INSERT INTO ims.access_tokens (user_id, token_hash, expires_at) VALUES (1, decode(repeat('aa', 32), 'hex'), now() + interval '1 day')",
                "DELETE FROM ims.orders",
                "CREATE TABLE ims.unapproved (id integer)",
                "CREATE ROLE ims_unapproved",
                "SET ROLE postgres",
            ):
                with pytest.raises(psycopg.Error):
                    runtime.execute(denied)
            assert runtime.execute(
                "SELECT has_schema_privilege(current_user, 'ims', 'CREATE')"
            ).fetchone() == (False,)
            assert runtime.execute(
                "SELECT has_database_privilege(current_user, current_database(), 'CREATE')"
            ).fetchone() == (False,)
            assert runtime.execute(
                "SELECT has_column_privilege(current_user, 'ims.predictive_alerts', 'status', 'UPDATE')"
            ).fetchone() == (True,)
            assert runtime.execute(
                "SELECT has_column_privilege(current_user, 'ims.predictive_alerts', 'created_by', 'UPDATE')"
            ).fetchone() == (False,)
            assert runtime.execute(
                "SELECT has_table_privilege(current_user, 'ims.predictive_alerts', 'DELETE')"
            ).fetchone() == (False,)
            with pytest.raises(psycopg.Error):
                runtime.execute("DELETE FROM ims.predictive_alerts")
            with pytest.raises(psycopg.Error):
                runtime.execute("UPDATE ims.predictive_alerts SET created_by = 1")
        with psycopg.connect(admin_dsn, autocommit=True) as admin:
            admin.execute(identity_rollback)
        with psycopg.connect(runtime_dsn, autocommit=True) as runtime, pytest.raises(psycopg.Error):
            runtime.execute("SELECT count(*) FROM ims.access_tokens")
        with psycopg.connect(admin_dsn, autocommit=True) as admin:
            admin.execute(identity_upgrade)
        with psycopg.connect(runtime_dsn, autocommit=True) as runtime:
            assert runtime.execute("SELECT count(*) FROM ims.access_tokens").fetchone() == (0,)
        with psycopg.connect(admin_dsn, autocommit=True) as admin:
            user_id = admin.execute("INSERT INTO ims.app_users (subject, role) VALUES ('alert-owner', 'writer') RETURNING user_id").fetchone()[0]
            warehouse_id = admin.execute("INSERT INTO ims.warehouses (name, location, capacity) VALUES ('Alert hub', 'Local', 10) RETURNING warehouse_id").fetchone()[0]
            product_id = admin.execute("INSERT INTO ims.products (name, unit_price) VALUES ('Alert product', 1) RETURNING product_id").fetchone()[0]
        with psycopg.connect(runtime_dsn, autocommit=True) as runtime:
            alert_id = runtime.execute("""
                INSERT INTO ims.predictive_alerts
                    (product_id, warehouse_id, available_stock,
                     predicted_seven_day_demand, observed_sales_days, created_by)
                VALUES (%s, %s, 0, 2, 7, %s) RETURNING alert_id
            """, (product_id, warehouse_id, user_id)).fetchone()[0]
            runtime.execute("""
                UPDATE ims.predictive_alerts
                SET status = 'acknowledged', version = version + 1,
                    acknowledged_by = %s, acknowledged_at = now()
                WHERE alert_id = %s
            """, (user_id, alert_id))
        with psycopg.connect(admin_dsn, autocommit=True) as admin:
            admin.execute(alert_rollback)
            assert admin.execute("SELECT count(*) FROM ims.predictive_alerts").fetchone() == (1,)
        with psycopg.connect(runtime_dsn, autocommit=True) as runtime, pytest.raises(psycopg.Error):
            runtime.execute("SELECT count(*) FROM ims.predictive_alerts")
        with psycopg.connect(admin_dsn, autocommit=True) as admin:
            admin.execute("GRANT SELECT, INSERT ON ims.predictive_alerts TO ims_runtime")
            admin.execute("""
                GRANT UPDATE (status, version, acknowledged_by, acknowledged_at,
                    resolved_by, resolved_at, updated_at)
                ON ims.predictive_alerts TO ims_runtime
            """)
            admin.execute("GRANT USAGE ON SEQUENCE ims.predictive_alerts_alert_id_seq TO ims_runtime")
        with psycopg.connect(runtime_dsn, autocommit=True) as runtime:
            assert runtime.execute("SELECT count(*) FROM ims.predictive_alerts").fetchone() == (1,)
        with psycopg.connect(admin_dsn, autocommit=True) as admin:
            for api_role in ("anon", "authenticated", "service_role"):
                assert admin.execute("SELECT count(*) FROM ims.audit_events").fetchone() == (1,)
                assert admin.execute(
                    "SELECT has_schema_privilege(%s, 'ims', 'USAGE')", (api_role,)
                ).fetchone() == (False,)
                assert admin.execute(
                    "SELECT has_table_privilege(%s, 'ims.predictive_alerts', 'SELECT,INSERT,UPDATE,DELETE')",
                    (api_role,),
                ).fetchone() == (False,)
                assert admin.execute(
                    "SELECT has_table_privilege(%s, 'public.alembic_version', 'SELECT,INSERT,UPDATE,DELETE')",
                    (api_role,),
                ).fetchone() == (False,)
            assert admin.execute(
                "SELECT relrowsecurity FROM pg_class WHERE oid='public.alembic_version'::regclass"
            ).fetchone() == (True,)
    finally:
        with psycopg.connect(admin_dsn, autocommit=True) as admin:
            admin.execute(rollback_sql)
            admin.execute("DROP ROLE ims_runtime")
            for api_role in ("anon", "authenticated", "service_role"):
                admin.execute(
                    sql.SQL("DROP ROLE {}").format(sql.Identifier(api_role))
                )
