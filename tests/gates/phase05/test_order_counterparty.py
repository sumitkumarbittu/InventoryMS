"""Preserve old sales without calling a supplier a customer."""

import os
import subprocess
import sys
import uuid
from decimal import Decimal
from pathlib import Path

import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[3]


def test_legacy_sales_survive_migration_with_unverified_label() -> None:
    raw = os.environ.get('IMS_TEST_DATABASE_URL')
    assert raw, 'Set IMS_TEST_DATABASE_URL to a local disposable PostgreSQL instance'
    admin = make_url(raw)
    assert admin.host in {'localhost', '127.0.0.1', '::1'}
    name = f'ims_counterparty_{uuid.uuid4().hex}'
    admin_dsn = admin.set(drivername='postgresql').render_as_string(hide_password=False)
    dsn = admin.set(drivername='postgresql', database=name).render_as_string(hide_password=False)
    with psycopg.connect(admin_dsn, autocommit=True) as connection:
        connection.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
    try:
        env = {**os.environ, 'IMS_ENVIRONMENT': 'test', 'IMS_DATABASE_URL': dsn}
        for target in ('0002_private_schema_indexes', 'head'):
            if target == 'head':
                with psycopg.connect(dsn) as connection:
                    vendor = connection.execute("INSERT INTO ims.vendors (name) VALUES ('Old supplier') RETURNING vendor_id").fetchone()[0]
                    connection.execute("INSERT INTO ims.orders (vendor_id, order_type, order_date, total_amount) "
                                       "VALUES (%s, 'sale', current_date, 7.50)", (vendor,))
            result = subprocess.run([sys.executable, '-m', 'alembic', 'upgrade', target],
                                    cwd=ROOT, env=env, capture_output=True, text=True, check=False)
            assert result.returncode == 0, result.stderr.replace(admin.password or '', '[REDACTED]')
        with psycopg.connect(dsn) as connection:
            assert connection.execute("SELECT count(*) FROM ims.orders").fetchone()[0] == 1
            row = connection.execute("SELECT vendor_id, customer_name, counterparty_status, total_amount "
                                     "FROM ims.orders").fetchone()
            assert row == (vendor, None, 'legacy_unverified', Decimal('7.50'))
            try:
                connection.execute("INSERT INTO ims.orders (order_type, order_date) VALUES ('sale', current_date)")
            except psycopg.errors.CheckViolation:
                connection.rollback()
            else:
                raise AssertionError('Sale without a customer must fail')
    finally:
        with psycopg.connect(admin_dsn, autocommit=True) as connection:
            connection.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(name)))
