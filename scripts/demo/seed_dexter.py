"""Seed the isolated Dexter Manufacturing presentation with illustrative transactions."""

import os
from datetime import date, timedelta

import psycopg
from sqlalchemy.engine import make_url


def seed(db: psycopg.Connection) -> None:
    if db.execute("SELECT EXISTS (SELECT 1 FROM ims.products UNION ALL SELECT 1 FROM ims.vendors)").fetchone()[0]:
        raise ValueError("Dexter sample records require an empty inventory database")
    suppliers = [
        ("Apex Alloy Works", "Metals", "Net 30"),
        ("Meridian Motion Components", "Mechanical parts", "Net 30"),
        ("Harbor Industrial Packaging", "Packaging", "Net 15"),
    ]
    supplier_ids = [db.execute("""
        INSERT INTO ims.vendors(name, product_categories, payment_terms) VALUES (%s,%s,%s)
        RETURNING vendor_id
    """, row).fetchone()[0] for row in suppliers]
    warehouses = [db.execute("""
        INSERT INTO ims.warehouses(name, location, capacity) VALUES (%s,%s,%s) RETURNING warehouse_id
    """, row).fetchone()[0] for row in (
        ("Dexter Assembly Warehouse", "Dehradun", 500),
        ("Dexter Distribution Hub", "Haridwar", 350),
    )]
    products = [
        ("Aluminium Motor Housing", "DX-MH-100", "Machined components", 1680, 1140, 20, 0, 12, 0),
        ("6204 Sealed Ball Bearing", "DX-BR-204", "Mechanical parts", 345, 215, 28, 1, 112, 36),
        ("Stainless Steel Drive Shaft", "DX-DS-240", "Machined components", 2280, 1600, 12, 0, 38, 11),
        ("M8 Socket Head Bolt Pack", "DX-BT-080", "Fasteners", 465, 275, 35, 1, 168, 58),
        ("Protective Transit Insert", "DX-PK-015", "Packaging", 185, 110, 24, 2, 50, 38),
    ]
    ids = []
    today = date.today()
    for index, (name, sku, category, price, cost, threshold, supplier, *levels) in enumerate(products):
        product = db.execute("""
            INSERT INTO ims.products(name, sku, category, unit_price, unit_cost, cost_currency, reorder_point, vendor_id)
            VALUES (%s,%s,%s,%s,%s,'INR',%s,%s) RETURNING product_id
        """, (name, sku, category, price, cost, threshold, supplier_ids[supplier])).fetchone()[0]
        ids.append(product)
        for warehouse, quantity in zip(warehouses, levels, strict=True):
            db.execute("""
                INSERT INTO ims.stock_levels(product_id, warehouse_id, current_stock) VALUES (%s,%s,%s)
            """, (product, warehouse, quantity))
            if quantity:
                db.execute("""
                    INSERT INTO ims.stock_movements(product_id, warehouse_id, delta, resulting_stock, reason)
                    VALUES (%s,%s,%s,%s,'Dexter illustrative opening stock')
                """, (product, warehouse, quantity, quantity))
        for day in range(1, 13):
            db.execute("""
                INSERT INTO ims.sales_history(product_id, warehouse_id, sale_date, quantity_sold,
                    unit_price, sale_currency, customer_type) VALUES (%s,%s,%s,%s,%s,'INR','wholesale')
            """, (product, warehouses[0], today - timedelta(days=day), 2 + (index * 3 + day % 4), price))
    db.execute("""
        UPDATE ims.warehouses w SET current_utilization = (
            SELECT sum(s.current_stock) FROM ims.stock_levels s WHERE s.warehouse_id=w.warehouse_id
        )
    """)
    for index, quantity, days, status in ((0, 48, 3, "confirmed"), (1, 84, 12, "delivered"), (4, 30, 6, "shipped")):
        cost = products[index][4]
        supplier = supplier_ids[products[index][6]]
        order = db.execute("""
            INSERT INTO ims.orders(vendor_id, order_type, order_date, expected_delivery, status, total_amount, notes)
            VALUES (%s,'purchase',%s,%s,%s,%s,'Illustrative Dexter purchase') RETURNING order_id
        """, (supplier, today - timedelta(days=days), today - timedelta(days=days-5), status, quantity * cost)).fetchone()[0]
        db.execute("INSERT INTO ims.order_items(order_id, product_id, quantity, unit_price) VALUES (%s,%s,%s,%s)",
                   (order, ids[index], quantity, cost))
    for index, quantity, from_days, due_days, delivered_days in ((1, 84, 10, 6, 7), (2, 40, 18, 13, 11), (4, 30, 3, -1, None)):
        cost = products[index][4]
        shipment = db.execute("""
            INSERT INTO ims.shipments(type,warehouse_id,vendor_id,carrier,tracking_number,status,
             shipment_date,expected_delivery,actual_delivery,total_value,notes)
            VALUES ('inbound',%s,%s,'Regional Freight',%s,%s,%s,%s,%s,%s,'Illustrative Dexter delivery')
            RETURNING shipment_id
        """, (warehouses[0], supplier_ids[products[index][6]], f"DX-IN-{index + 1:04}",
              "delivered" if delivered_days is not None else "in_transit", today - timedelta(days=from_days),
              today - timedelta(days=due_days), today - timedelta(days=delivered_days) if delivered_days is not None else None,
              quantity * cost)).fetchone()[0]
        db.execute("INSERT INTO ims.shipment_items(shipment_id,product_id,quantity,unit_price) VALUES (%s,%s,%s,%s)",
                   (shipment, ids[index], quantity, cost))


if __name__ == "__main__":
    url = make_url(os.environ["IMS_DATABASE_URL"]).set(drivername="postgresql")
    if url.host not in {"localhost", "127.0.0.1", "::1"} or not url.database.startswith("ims_demo_dexter_"):
        raise SystemExit("Use an isolated local ims_demo_dexter_* database")
    with psycopg.connect(url.render_as_string(hide_password=False)) as connection:
        seed(connection)
    print("Dexter illustrative inventory seeded")
