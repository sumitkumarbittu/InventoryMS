"""Observed supplier timing and currency-safe annual ABC valuation."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from backend.app.operational_insights import classify_abc
from tests.gates.phase03.test_operations import client, engine  # noqa: F401
from tests.gates.phase05.test_identity import _header, _issue


def test_abc_threshold_crossing_and_zero_total():
    values = [(1, Decimal(80)), (2, Decimal(15)), (3, Decimal(5)), (4, Decimal(0))]
    assert classify_abc(values) == {1: "A", 2: "B", 3: "C", 4: "C"}
    assert classify_abc([(1, Decimal(0))]) == {1: None}
    with pytest.raises(ValueError):
        classify_abc([(1, Decimal(-1))])
    with pytest.raises(ValueError):
        classify_abc([(1, Decimal(1)), (1, Decimal(2))])
    with pytest.raises(ValueError):
        classify_abc(values, Decimal("0.95"), Decimal("0.80"))
    assert classify_abc(values, Decimal("0.70"), Decimal("0.90"))[2] == "B"


def test_supplier_observations_and_unavailable_state(client: TestClient, engine: Engine):  # noqa: F811
    reader = _issue(engine, "insight-reader", "reader")
    assert client.get("/api/v1/insights/supplier-reliability").status_code == 401
    with engine.begin() as connection:
        vendor_a = connection.execute(text("INSERT INTO ims.vendors (name) VALUES ('Observed supplier') RETURNING vendor_id")).scalar_one()
        vendor_b = connection.execute(text("INSERT INTO ims.vendors (name) VALUES ('Missing supplier') RETURNING vendor_id")).scalar_one()
        warehouse = connection.execute(text("INSERT INTO ims.warehouses (name, location, capacity) VALUES ('Test hub','Local',100) RETURNING warehouse_id")).scalar_one()
        shipped = date.today() - timedelta(days=4)
        for vendor, expected, actual in ((vendor_a, shipped + timedelta(days=2), shipped + timedelta(days=1)),
                                         (vendor_a, shipped + timedelta(days=2), shipped + timedelta(days=3)),
                                         (vendor_b, None, None)):
            connection.execute(text("""
                INSERT INTO ims.shipments (type, warehouse_id, vendor_id, status, shipment_date,
                    expected_delivery, actual_delivery)
                VALUES ('inbound', :warehouse, :vendor, 'delivered', :shipped, :expected, :actual)
            """), {"warehouse": warehouse, "vendor": vendor, "shipped": shipped,
                    "expected": expected, "actual": actual})
    response = client.get("/api/v1/insights/supplier-reliability?months=1", headers=_header(reader))
    assert response.status_code == 200
    rows = {row["supplier_id"]: row for row in response.json()["data"]["suppliers"]}
    assert rows[vendor_a]["observed_count"] == 2 and rows[vendor_a]["on_time_rate"] == 0.5
    assert rows[vendor_a]["mean_actual_lead_days"] == 2.0
    assert rows[vendor_b]["observed_count"] == 0 and rows[vendor_b]["on_time_rate"] is None
    assert rows[vendor_b]["status"] == "unavailable" and rows[vendor_b]["incomplete_count"] == 1


def test_abc_separates_currency_and_unknown_values(client: TestClient, engine: Engine):  # noqa: F811
    reader = _issue(engine, "abc-reader", "reader")
    with engine.begin() as connection:
        warehouse = connection.execute(text("INSERT INTO ims.warehouses (name, location, capacity) VALUES ('Value hub','Local',100) RETURNING warehouse_id")).scalar_one()
        products = [connection.execute(text("""
            INSERT INTO ims.products (name, unit_price, unit_cost, cost_currency)
            VALUES (:name, 1, :cost, :currency) RETURNING product_id
        """), {"name": f"Value product {i}", "cost": 1 if i < 3 else None,
                "currency": "INR" if i < 3 else None}).scalar_one() for i in range(6)]
        for i, (product, qty) in enumerate(zip(products, (80, 15, 5, 7, 9, 11), strict=True)):
            connection.execute(text("""
                INSERT INTO ims.sales_history (product_id, warehouse_id, sale_date, quantity_sold, unit_price, sale_currency)
                VALUES (:product, :warehouse, current_date, :qty, 1, :currency)
            """), {"product": product, "warehouse": warehouse, "qty": qty,
                     "currency": "USD" if i == 3 else None if i == 4 else "EUR" if i == 5 else "INR"})
        connection.execute(text("""
            INSERT INTO ims.sales_history (product_id, warehouse_id, sale_date, quantity_sold, unit_price, sale_currency)
            VALUES (:product, :warehouse, current_date, 1, 1, 'USD')
        """), {"product": products[5], "warehouse": warehouse})
    response = client.get("/api/v1/insights/abc?months=1", headers=_header(reader))
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "classified"
    assert {(row["valuation_basis"], row["currency"]): Decimal(row["total_annual_value"])
            for row in data["groups"]} == {("annual_consumption_cost", "INR"): Decimal(1200),
                                           ("annualized_sales_revenue_proxy", "USD"): Decimal(84)}
    assert {row["product_id"]: row["abc_class"] for row in data["items"][:3]} == dict(zip(products[:3], "ABC", strict=True))
    assert data["items"][3]["valuation_basis"] == "annualized_sales_revenue_proxy"
    assert data["items"][4]["abc_class"] is None and data["items"][4]["reason"] == "missing_cost_or_currency"
    assert data["items"][5]["abc_class"] is None and data["items"][5]["reason"] == "mixed_sales_currencies"
    assert client.get("/api/v1/insights/abc?months=0", headers=_header(reader)).status_code == 422
    assert client.get("/api/v1/insights/abc?a_cutoff=0.95&b_cutoff=0.80", headers=_header(reader)).status_code == 422


def test_dashboard_inventory_cost_requires_complete_single_currency(client: TestClient, engine: Engine):  # noqa: F811
    reader = _issue(engine, "dashboard-value-reader", "reader")
    with engine.begin() as connection:
        warehouse = connection.execute(text("""
            INSERT INTO ims.warehouses (name, location, capacity)
            VALUES ('Valuation hub', 'Local', 100) RETURNING warehouse_id
        """)).scalar_one()
        first = connection.execute(text("""
            INSERT INTO ims.products (name, unit_price, unit_cost, cost_currency)
            VALUES ('Known INR', 5, 3, 'INR') RETURNING product_id
        """)).scalar_one()
        second = connection.execute(text("""
            INSERT INTO ims.products (name, unit_price, unit_cost, cost_currency)
            VALUES ('Known USD', 7, 4, 'USD') RETURNING product_id
        """)).scalar_one()
        for product in (first, second):
            connection.execute(text("""
                INSERT INTO ims.stock_levels (product_id, warehouse_id, current_stock)
                VALUES (:product, :warehouse, 2)
            """), {"product": product, "warehouse": warehouse})
    path = "/api/v1/analytics/dashboard"
    mixed = client.get(path, headers=_header(reader)).json()["data"]["summary_metrics"]
    assert mixed["total_inventory_value"] == "Unavailable"
    assert mixed["inventory_value_basis"] == "missing_or_mixed_cost_currency"
    with engine.begin() as connection:
        connection.execute(text("UPDATE ims.products SET cost_currency='INR' WHERE product_id=:id"),
                           {"id": second})
    comparable = client.get(path, headers=_header(reader)).json()["data"]["summary_metrics"]
    assert comparable["total_inventory_value"] == "INR 14.00"
    overview = client.get(path, params={"overview_only": "true"}, headers=_header(reader)).json()["data"]
    assert overview["summary_metrics"] == comparable
    assert set(overview) == {"summary_metrics", "top_products", "low_stock_alerts"}
    assert len(overview["low_stock_alerts"]) <= 5
    with engine.begin() as connection:
        connection.execute(text("UPDATE ims.products SET unit_cost=NULL WHERE product_id=:id"),
                           {"id": second})
    missing = client.get(path, headers=_header(reader)).json()["data"]["summary_metrics"]
    assert missing["total_inventory_value"] == "Unavailable"


def test_legacy_analytics_never_infer_or_mix_monetary_units(client: TestClient, engine: Engine):  # noqa: F811
    reader = _issue(engine, "currency-reader", "reader")
    with engine.begin() as connection:
        vendor = connection.execute(text("INSERT INTO ims.vendors (name) VALUES ('Currency vendor') RETURNING vendor_id")).scalar_one()
        warehouse = connection.execute(text("INSERT INTO ims.warehouses (name, location, capacity) VALUES ('Currency hub', 'Local', 100) RETURNING warehouse_id")).scalar_one()
        product = connection.execute(text("INSERT INTO ims.products (name, unit_price, unit_cost, cost_currency, vendor_id) VALUES ('Currency product', 12, 4, 'INR', :vendor) RETURNING product_id"), {"vendor": vendor}).scalar_one()
        connection.execute(text("INSERT INTO ims.stock_levels (product_id, warehouse_id, current_stock) VALUES (:product, :warehouse, 3)"), {"product": product, "warehouse": warehouse})
        connection.execute(text("INSERT INTO ims.sales_history (product_id, warehouse_id, sale_date, quantity_sold, unit_price, sale_currency) VALUES (:product, :warehouse, current_date, 1, 12, 'INR'), (:product, :warehouse, current_date, 1, 12, 'USD')"), {"product": product, "warehouse": warehouse})
        connection.execute(text("INSERT INTO ims.orders (order_type, vendor_id, order_date, status, total_amount) VALUES ('purchase', :vendor, current_date, 'pending', 500)"), {"vendor": vendor})
    headers = _header(reader)
    sales = client.get("/api/v1/analytics/sales-trends", headers=headers).json()["data"]
    assert sales[0]["total_quantity"] == 2
    assert sales[0]["total_revenue"] is None and sales[0]["sale_currency"] is None
    costs = client.get("/api/v1/analytics/dashboard", headers=headers).json()["data"]["cost_analysis"]
    assert costs[0]["total_value"] == "12.00" and costs[0]["cost_currency"] == "INR"
    assert costs[0]["avg_profit_per_unit"] is None
    vendor_rows = client.get("/api/v1/analytics/vendor-performance", headers=headers).json()["data"]
    assert vendor_rows[0]["total_sales"] is None and vendor_rows[0]["avg_order_value"] is None
    vendor_list = client.get("/api/v1/vendors", headers=headers).json()["data"]
    assert vendor_list[0]["total_sales"] is None
    vendor_detail = client.get(f"/api/v1/vendors/{vendor}", headers=headers).json()["performance"]
    assert vendor_detail["total_orders"] == 1
    assert vendor_detail["total_sales"] is None and vendor_detail["avg_order_value"] is None
