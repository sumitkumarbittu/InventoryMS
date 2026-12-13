"""Seed deterministic, labelled UI demonstration records in an empty local database.

Usage: IMS_DEMO_DATABASE_URL=postgresql://...@127.0.0.1/ims_demo_name \
    .venv/bin/python scripts/validation/phase04_demo.py
"""

import os
from datetime import date, timedelta
from urllib.parse import urlsplit

import psycopg


ANCHOR = date(2026, 12, 1)
TABLES = ("vendors", "warehouses", "products", "stock_levels", "orders",
          "order_items", "shipments", "shipment_items", "sales_history")


def seed(connection: psycopg.Connection) -> dict[str, int]:
    with connection.transaction():
        counts = {table: connection.execute(f"SELECT count(*) FROM ims.{table}").fetchone()[0]
                  for table in TABLES}
        if any(counts.values()):
            raise ValueError("Demo seeding requires an empty, isolated ims schema")

        vendor_ids = [connection.execute(
            "INSERT INTO ims.vendors (name, contact_person, email, rating, payment_terms) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING vendor_id",
            (f"[DEMO] Trade Partner {i:02d}", f"Demo Contact {i:02d}",
             f"partner{i:02d}@example.invalid", (i % 5) + 0.5, "Net 30"),
        ).fetchone()[0] for i in range(1, 11)]
        warehouses = [
            ("[DEMO] North Hub", "Dehradun"),
            ("[DEMO] Central Hub", "Delhi"),
            ("[DEMO] South Hub", "Bengaluru"),
        ]
        warehouse_ids = [connection.execute(
            "INSERT INTO ims.warehouses (name, location, capacity) VALUES (%s, %s, 3000) "
            "RETURNING warehouse_id", item,
        ).fetchone()[0] for item in warehouses]
        categories = ("Electronics", "Office", "Home", "Packaging", "Maintenance")
        product_ids = [connection.execute(
            "INSERT INTO ims.products (name, sku, category, unit_price, unit_cost, cost_currency, vendor_id, reorder_point) "
            "VALUES (%s, %s, %s, %s, %s, 'INR', %s, %s) RETURNING product_id",
            (f"[DEMO] {categories[(i-1)%5]} Item {i:02d}", f"DEMO-{i:04d}",
             categories[(i-1)%5], 8 + (i * 7) % 95, 5 + (i * 5) % 70,
             vendor_ids[(i-1)%10], 12 + i % 8),
        ).fetchone()[0] for i in range(1, 51)]
        utilization = [0, 0, 0]
        for i, product_id in enumerate(product_ids, 1):
            for j, warehouse_id in enumerate(warehouse_ids):
                stock = (i * 7 + j * 13) % 61
                utilization[j] += stock
                connection.execute(
                    "INSERT INTO ims.stock_levels (product_id, warehouse_id, current_stock) "
                    "VALUES (%s, %s, %s)", (product_id, warehouse_id, stock),
                )
                if stock:
                    connection.execute(
                        "INSERT INTO ims.stock_movements "
                        "(product_id, warehouse_id, delta, resulting_stock, reason) "
                        "VALUES (%s, %s, %s, %s, 'demo opening balance')",
                        (product_id, warehouse_id, stock, stock),
                    )
        for warehouse_id, used in zip(warehouse_ids, utilization):
            connection.execute(
                "UPDATE ims.warehouses SET current_utilization = %s WHERE warehouse_id = %s",
                (used, warehouse_id),
            )
        for i in range(1, 101):
            product_index = (i * 3) % 50
            qty = 2 + i % 11
            price = 8 + ((product_index + 1) * 7) % 95
            order_id = connection.execute(
                "INSERT INTO ims.orders (vendor_id, customer_name, order_type, order_date, status, "
                "total_amount, payment_terms, notes) VALUES (%s, %s, %s, %s, %s, %s, 'Net 30', %s) "
                "RETURNING order_id",
                (vendor_ids[(i-1)%10] if i % 2 else None,
                 None if i % 2 else f'[DEMO] Customer {i:02d}',
                 'purchase' if i % 2 else 'sale',
                 ANCHOR - timedelta(days=i % 90),
                 ('pending', 'confirmed', 'shipped', 'delivered')[i % 4],
                 qty * price, '[DEMO] Synthetic order for interface review'),
            ).fetchone()[0]
            connection.execute(
                "INSERT INTO ims.order_items (order_id, product_id, quantity, unit_price) "
                "VALUES (%s, %s, %s, %s)",
                (order_id, product_ids[product_index], qty, price),
            )
        for i in range(1, 51):
            qty = 1 + i % 8
            price = 8 + ((i * 7) % 95)
            shipment_id = connection.execute(
                "INSERT INTO ims.shipments (type, warehouse_id, vendor_id, customer_name, "
                "carrier, status, shipment_date, total_value, notes) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING shipment_id",
                ('inbound' if i % 2 else 'outbound', warehouse_ids[(i-1)%3],
                 vendor_ids[(i-1)%10], '[DEMO] Customer' if i % 2 == 0 else None,
                 '[DEMO] Local Carrier', ('pending', 'in_transit', 'delivered')[i % 3],
                 ANCHOR - timedelta(days=i % 45), qty * price,
                 '[DEMO] Synthetic shipment for interface review'),
            ).fetchone()[0]
            connection.execute(
                "INSERT INTO ims.shipment_items (shipment_id, product_id, quantity, unit_price) "
                "VALUES (%s, %s, %s, %s)",
                (shipment_id, product_ids[(i-1)%50], qty, price),
            )
        for i, product_id in enumerate(product_ids):
            for month in range(6):
                connection.execute(
                    "INSERT INTO ims.sales_history (product_id, warehouse_id, sale_date, "
                    "quantity_sold, unit_price, sale_currency, customer_type) VALUES (%s, %s, %s, %s, %s, 'INR', %s)",
                    (product_id, warehouse_ids[(i + month) % 3],
                     ANCHOR - timedelta(days=month * 30 + i % 12),
                     1 + (i + month) % 9, 8 + ((i + 1) * 7) % 95,
                     ('retail', 'wholesale', 'online')[i % 3]),
                )
    return {table: connection.execute(f"SELECT count(*) FROM ims.{table}").fetchone()[0]
            for table in TABLES}


def main() -> None:
    dsn = os.environ.get("IMS_DEMO_DATABASE_URL", "")
    url = urlsplit(dsn)
    if url.hostname not in {"localhost", "127.0.0.1", "::1"} or not url.path.lstrip('/').startswith('ims_demo_'):
        raise SystemExit("Refusing to seed: target must be a local ims_demo_* database")
    with psycopg.connect(dsn) as connection:
        counts = seed(connection)
    print("Synthetic demonstration fixture:", counts)


if __name__ == "__main__":
    main()
