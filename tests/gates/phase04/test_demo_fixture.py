"""The UI fixture seeds only a fresh disposable PostgreSQL database."""

import os
import subprocess
import sys
import uuid
from pathlib import Path

import psycopg
import pytest
from psycopg import sql
from sqlalchemy.engine import make_url

from scripts.validation.phase04_demo import seed

ROOT = Path(__file__).resolve().parents[3]


def test_demo_fixture_integrity_and_no_overwrite() -> None:
    raw = os.environ.get('IMS_TEST_DATABASE_URL')
    assert raw, 'Set IMS_TEST_DATABASE_URL to a disposable local PostgreSQL instance'
    admin = make_url(raw)
    assert admin.host in {'localhost', '127.0.0.1', '::1'}
    name = f'ims_demo_gate_{uuid.uuid4().hex}'
    admin_dsn = admin.set(drivername='postgresql').render_as_string(hide_password=False)
    demo_dsn = admin.set(drivername='postgresql', database=name).render_as_string(hide_password=False)
    with psycopg.connect(admin_dsn, autocommit=True) as connection:
        connection.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
    try:
        migrated = subprocess.run(
            [sys.executable, '-m', 'alembic', 'upgrade', 'head'], cwd=ROOT,
            env={**os.environ, 'IMS_ENVIRONMENT': 'test', 'IMS_DATABASE_URL': demo_dsn},
            capture_output=True, text=True, check=False,
        )
        assert migrated.returncode == 0, migrated.stderr.replace(admin.password or '', '[REDACTED]')
        with psycopg.connect(demo_dsn) as connection:
            counts = seed(connection)
            assert counts['products'] == 50
            assert counts['vendors'] == 10
            assert counts['warehouses'] == 3
            assert counts['stock_levels'] == 150
            assert counts['orders'] == counts['order_items'] == 100
            assert counts['shipments'] == counts['shipment_items'] == 50
            assert counts['sales_history'] == 300
            assert connection.execute("SELECT count(*) FROM ims.orders WHERE order_type = 'sale' "
                                      "AND vendor_id IS NULL AND customer_name LIKE '[DEMO] Customer %'").fetchone()[0] == 50
            assert connection.execute('SELECT count(*) FROM ims.products WHERE name NOT LIKE %s',
                                      ('[DEMO]%',)).fetchone()[0] == 0
            assert connection.execute('SELECT count(*) FROM ims.orders o JOIN ims.order_items i '
                                      'USING (order_id) WHERE o.total_amount <> i.total_price').fetchone()[0] == 0
            assert connection.execute('SELECT count(*) FROM ims.shipments s JOIN ims.shipment_items i '
                                      'USING (shipment_id) WHERE s.total_value <> i.total_price').fetchone()[0] == 0
            assert connection.execute('SELECT count(*) FROM ims.warehouses w JOIN '
                                      '(SELECT warehouse_id, sum(current_stock) used FROM ims.stock_levels '
                                      'GROUP BY warehouse_id) s USING (warehouse_id) '
                                      'WHERE w.current_utilization <> s.used').fetchone()[0] == 0
            with pytest.raises(ValueError, match='empty, isolated'):
                seed(connection)
    finally:
        with psycopg.connect(admin_dsn, autocommit=True) as connection:
            connection.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(name)))
