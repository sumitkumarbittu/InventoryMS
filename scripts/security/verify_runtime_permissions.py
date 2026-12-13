"""Verify effective G02 permissions through the real ims_runtime login.

Reads IMS_RUNTIME_DATABASE_URL from the server environment. The single test row
is inserted with an explicit ID and rolled back, so no persistent row or sequence
change is made. Prints only assertion results, never connection details.
"""

import os
import sys
from pathlib import Path

import psycopg
from sqlalchemy.engine import make_url

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.security.redaction import run_guarded

TABLE_PRIVILEGES = {
    "vendors": "SELECT,INSERT,UPDATE,DELETE",
    "warehouses": "SELECT,INSERT,UPDATE",
    "products": "SELECT",
    "stock_levels": "SELECT,INSERT,UPDATE",
    "orders": "SELECT,INSERT",
    "order_items": "SELECT,INSERT",
    "shipments": "SELECT,INSERT",
    "shipment_items": "SELECT,INSERT",
    "sales_history": "SELECT",
    "forecasting_data": "INSERT",
    "stock_movements": "INSERT",
    "low_stock_products": "SELECT",
    "warehouse_utilization": "",
    "app_users": "SELECT",
    "access_tokens": "",
    "password_credentials": "SELECT",
    "app_sessions": "SELECT,INSERT",
    "audit_events": "INSERT",
    "predictive_alerts": "SELECT,INSERT",
}
SEQUENCES = {
    "vendors_vendor_id_seq", "warehouses_warehouse_id_seq",
    "products_product_id_seq", "stock_levels_stock_id_seq",
    "orders_order_id_seq", "order_items_item_id_seq",
    "shipments_shipment_id_seq", "shipment_items_item_id_seq",
    "forecasting_data_forecast_id_seq", "stock_movements_movement_id_seq",
    "audit_events_event_id_seq",
    "predictive_alerts_alert_id_seq",
}


def main() -> None:
    dsn = os.environ.get("IMS_RUNTIME_DATABASE_URL")
    if not dsn:
        raise SystemExit("IMS_RUNTIME_DATABASE_URL is required")
    safe_dsn = make_url(dsn).set(drivername="postgresql").render_as_string(hide_password=False)
    with psycopg.connect(safe_dsn, autocommit=True, connect_timeout=10, sslmode="require") as db:
        assert db.execute("SELECT current_user").fetchone() == ("ims_runtime",)
        assert db.execute("""
            SELECT rolcanlogin, rolsuper, rolcreaterole, rolcreatedb,
                   rolreplication, rolbypassrls
            FROM pg_roles WHERE rolname = current_user
        """).fetchone() == (True, False, False, False, False, False)
        assert db.execute("""
            SELECT count(*) FROM pg_auth_members
            WHERE member = (SELECT oid FROM pg_roles WHERE rolname = current_user)
        """).fetchone() == (0,)
        assert db.execute("""
            SELECT has_schema_privilege(current_user, 'ims', 'USAGE'),
                   has_schema_privilege(current_user, 'ims', 'CREATE'),
                   has_database_privilege(current_user, current_database(), 'CREATE'),
                   has_schema_privilege(current_user, 'public', 'CREATE'),
                   has_schema_privilege(current_user, 'auth', 'USAGE'),
                   has_schema_privilege(current_user, 'storage', 'USAGE')
        """).fetchone() == (True, False, False, False, False, False)
        for table, allowed in TABLE_PRIVILEGES.items():
            for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER"):
                actual = db.execute(
                    "SELECT has_table_privilege(current_user, %s, %s)",
                    (f"ims.{table}", privilege),
                ).fetchone()[0]
                assert actual == (privilege in allowed.split(",")), (table, privilege)
        for sequence in SEQUENCES | {"sales_history_sale_id_seq"}:
            actual = db.execute(
                "SELECT has_sequence_privilege(current_user, %s, 'USAGE')",
                (f"ims.{sequence}",),
            ).fetchone()[0]
            assert actual == (sequence in SEQUENCES), sequence
        assert db.execute("""
            SELECT has_column_privilege(current_user, 'ims.app_sessions', 'revoked_at', 'UPDATE'),
                   has_column_privilege(current_user, 'ims.app_sessions', 'session_digest', 'UPDATE'),
                   has_column_privilege(current_user, 'ims.password_credentials', 'failed_attempts', 'UPDATE'),
                   has_column_privilege(current_user, 'ims.password_credentials', 'password_hash', 'UPDATE')
        """).fetchone() == (True, False, True, False)
        assert db.execute("""
            SELECT has_column_privilege(current_user, 'ims.predictive_alerts', 'status', 'UPDATE'),
                   has_column_privilege(current_user, 'ims.predictive_alerts', 'created_by', 'UPDATE'),
                   has_column_privilege(current_user, 'ims.predictive_alerts', 'available_stock', 'UPDATE')
        """).fetchone() == (True, False, False)
        assert db.execute("""
            SELECT has_column_privilege(current_user, 'ims.products', 'name', 'INSERT'),
                   has_column_privilege(current_user, 'ims.products', 'name', 'UPDATE'),
                   has_column_privilege(current_user, 'ims.products', 'unit_cost', 'INSERT'),
                   has_column_privilege(current_user, 'ims.products', 'unit_cost', 'UPDATE'),
                   has_column_privilege(current_user, 'ims.products', 'cost_currency', 'INSERT'),
                   has_column_privilege(current_user, 'ims.products', 'cost_currency', 'UPDATE')
        """).fetchone() == (True, True, False, False, False, False)
        for api_role in ("anon", "authenticated", "service_role"):
            assert db.execute(
                "SELECT has_schema_privilege(%s, 'ims', 'USAGE')", (api_role,)
            ).fetchone() == (False,)
            for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE"):
                assert db.execute(
                    "SELECT has_table_privilege(%s, 'public.alembic_version', %s)",
                    (api_role, privilege),
                ).fetchone() == (False,)
        assert db.execute(
            "SELECT relrowsecurity FROM pg_class WHERE oid='public.alembic_version'::regclass"
        ).fetchone() == (True,)
        assert db.execute("SELECT count(*) FROM ims.products").fetchone()[0] >= 0
        assert db.execute("SELECT count(*) FROM ims.low_stock_products").fetchone()[0] >= 0
        assert db.execute("SELECT count(*) FROM ims.predictive_alerts").fetchone()[0] >= 0
        db.execute("BEGIN")
        try:
            db.execute(
                "INSERT INTO ims.vendors (vendor_id, name) VALUES (-987654321, 'G02 permission probe')"
            )
            assert db.execute(
                "UPDATE ims.vendors SET name='G02 updated probe' WHERE vendor_id=-987654321 RETURNING vendor_id"
            ).fetchone() == (-987654321,)
            assert db.execute(
                "DELETE FROM ims.vendors WHERE vendor_id=-987654321 RETURNING vendor_id"
            ).fetchone() == (-987654321,)
        finally:
            db.execute("ROLLBACK")
        for forbidden in (
            "SELECT * FROM ims.stock_movements",
            "SELECT * FROM ims.audit_events",
            "UPDATE ims.app_users SET role='writer'",
            "UPDATE ims.access_tokens SET token_hash=decode(repeat('aa',32),'hex')",
            "SELECT * FROM auth.users",
            "SELECT * FROM storage.objects",
            "DELETE FROM ims.orders WHERE false",
            "DELETE FROM ims.predictive_alerts WHERE false",
            "UPDATE ims.predictive_alerts SET created_by = 1 WHERE false",
            "UPDATE ims.products SET unit_cost = 1 WHERE false",
            "INSERT INTO ims.products (name, unit_price, unit_cost) VALUES ('forbidden', 1, 1)",
            "CREATE TABLE ims.g02_forbidden (id integer)",
            "CREATE ROLE ims_g02_forbidden",
            "SET ROLE postgres",
        ):
            try:
                db.execute(forbidden)
            except psycopg.Error:
                continue
            raise AssertionError(f"Prohibited operation succeeded: {forbidden}")
    print("G02 effective permissions PASS: runtime login, matrix, writes, denials, API isolation")


if __name__ == "__main__":
    run_guarded(main)
