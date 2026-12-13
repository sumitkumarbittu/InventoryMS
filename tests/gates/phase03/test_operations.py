"""Operational API checks against disposable migrated PostgreSQL databases."""

import os
import subprocess
import sys
import uuid
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url

from backend.app.deps import get_engine
from backend.app.main import app
from backend.app.settings import Settings, get_settings

ROOT = Path(__file__).resolve().parents[3]
READER = {"Authorization": "Bearer reader-test"}
WRITER = {"Authorization": "Bearer writer-test"}


@pytest.fixture
def engine() -> Iterator[Engine]:
    raw = os.environ.get("IMS_TEST_DATABASE_URL")
    assert raw, "Set IMS_TEST_DATABASE_URL to a disposable local PostgreSQL instance"
    admin = make_url(raw)
    assert admin.host in {"localhost", "127.0.0.1", "::1"}
    name = f"ims_api_{uuid.uuid4().hex}"
    admin_dsn = admin.set(drivername="postgresql").render_as_string(hide_password=False)
    with psycopg.connect(admin_dsn, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    url = admin.set(drivername="postgresql+psycopg", database=name)
    dsn = url.render_as_string(hide_password=False)
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=ROOT,
        env={**os.environ, "IMS_DATABASE_URL": dsn},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr.replace(
        admin.password or "", "[REDACTED]"
    )
    engine = create_engine(url)
    try:
        yield engine
    finally:
        engine.dispose()
        with psycopg.connect(admin_dsn, autocommit=True) as connection:
            connection.execute(
                sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name))
            )


@pytest.fixture
def client(engine: Engine) -> Iterator[TestClient]:
    app.dependency_overrides[get_engine] = lambda: engine
    app.dependency_overrides[get_settings] = lambda: Settings(
        environment="test", read_token="reader-test", write_token="writer-test"
    )
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def test_session_capabilities(client: TestClient) -> None:
    reader = client.get('/api/v1/session', headers=READER)
    writer = client.get('/api/v1/session', headers=WRITER)
    invalid = client.get('/api/v1/session', headers={'Authorization': 'Bearer invalid'})
    assert reader.status_code == writer.status_code == 200
    assert reader.json() == {'success': True, 'data': {
        'subject': 'test-reader', 'role': 'reader', 'can_write': False, 'expires_at': None,
    }}
    assert writer.json() == {'success': True, 'data': {
        'subject': 'test-writer', 'role': 'writer', 'can_write': True, 'expires_at': None,
    }}
    assert invalid.status_code == 401
    assert 'reader-test' not in str(reader.json())
    assert 'writer-test' not in str(writer.json())


def catalog(client: TestClient) -> tuple[int, int, int]:
    vendor = client.post("/api/v1/vendors", json={"name": "Acme"}, headers=WRITER)
    warehouse = client.post(
        "/api/v1/warehouses",
        json={"name": "North", "location": "Lab", "capacity": 12},
        headers=WRITER,
    )
    assert vendor.status_code == warehouse.status_code == 201
    vendor_id = vendor.json()["data"]["vendor_id"]
    warehouse_id = warehouse.json()["data"]["warehouse_id"]
    product = client.post(
        "/api/v1/products",
        json={"name": "Widget", "unit_price": "2.50", "vendor_id": vendor_id},
        headers=WRITER,
    )
    assert product.status_code == 201
    return vendor_id, warehouse_id, product.json()["data"]["product_id"]


def test_server_listing_bounds_search_sort_and_filter(client: TestClient) -> None:
    for name, category in (("Alpha", "Parts"), ("Beta", "Tools"), ("Gamma", "Parts")):
        response = client.post("/api/v1/products", json={
            "name": name, "category": category, "unit_price": "2.00",
        }, headers=WRITER)
        assert response.status_code == 201
    first = client.get("/api/v1/products?page_size=1&sort_by=name&direction=desc", headers=READER)
    second = client.get("/api/v1/products?page_size=1&page=2&sort_by=name&direction=desc", headers=READER)
    assert first.status_code == second.status_code == 200
    assert first.json()["meta"]["total"] == 3
    assert first.json()["meta"]["pages"] == 3
    assert first.json()["data"][0]["name"] == "Gamma"
    assert second.json()["data"][0]["name"] == "Beta"
    filtered = client.get("/api/v1/products?filter=Parts&q=alp", headers=READER)
    assert filtered.status_code == 200
    assert filtered.json()["meta"]["total"] == 1
    assert filtered.json()["data"][0]["name"] == "Alpha"
    assert set(filtered.json()["meta"]["filters"]) == {"Parts", "Tools"}
    assert client.get("/api/v1/products?page_size=101", headers=READER).status_code == 422
    assert client.get("/api/v1/products?sort_by=vendor_name", headers=READER).status_code == 422
    assert client.get("/api/v1/vendors?filter=Parts", headers=READER).status_code == 422


def test_server_search_reaches_records_beyond_first_page(client: TestClient, engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(text("""
            INSERT INTO ims.products (name, sku, unit_price)
            SELECT 'Catalog ' || n, 'CAT-' || n, 1
            FROM generate_series(1, 101) AS n
        """))
    first = client.get('/api/v1/products', headers=READER)
    assert first.status_code == 200
    assert len(first.json()['data']) == 100
    assert first.json()['meta']['total'] == 101
    searched = client.get('/api/v1/products?q=CAT-101', headers=READER)
    assert searched.status_code == 200
    assert [row['sku'] for row in searched.json()['data']] == ['CAT-101']


def test_sale_order_requires_customer_not_supplier(client: TestClient) -> None:
    vendor_id, _, product_id = catalog(client)
    base = {"order_type": "sale", "order_date": str(date.today())}
    items = [{"product_id": product_id, "quantity": 2, "unit_price": "2.50"}]
    for wrong in ({**base, "vendor_id": vendor_id},
                  {**base, "vendor_id": vendor_id, "customer_name": "Buyer"},
                  {**base, "customer_name": "  "}):
        response = client.post('/api/v1/orders', json={"order": wrong, "items": items}, headers=WRITER)
        assert response.status_code == 422
    created = client.post('/api/v1/orders', json={"order": {**base, "customer_name": "Buyer"},
                                               "items": items}, headers=WRITER)
    assert created.status_code == 201, created.text
    listed = client.get('/api/v1/orders', headers=READER).json()['data']
    assert listed[0]['counterparty_name'] == 'Buyer'
    assert listed[0]['vendor_id'] is None
    assert listed[0]['vendor_name'] is None
    detail = client.get(f"/api/v1/orders/{created.json()['data']['order_id']}", headers=READER).json()['data']
    assert detail['customer_name'] == 'Buyer'
    assert detail['counterparty_name'] == 'Buyer'


def test_auth_catalog_validation_and_readiness(client: TestClient) -> None:
    assert client.get("/api/v1/products").status_code == 401
    assert (
        client.get(
            "/api/v1/products", headers={"Authorization": "Bearer bad"}
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/vendors", json={"name": "Denied"}, headers=READER
        ).status_code
        == 403
    )
    assert (
        client.post("/api/v1/vendors", json={"name": ""}, headers=WRITER).status_code
        == 422
    )
    vendor_id, warehouse_id, product_id = catalog(client)
    assert client.get(f"/api/v1/vendors/{vendor_id}", headers=READER).status_code == 200
    assert (
        client.get(f"/api/v1/warehouses/{warehouse_id}", headers=READER).status_code
        == 200
    )
    assert (
        client.get(f"/api/v1/products/{product_id}", headers=READER).status_code == 200
    )
    assert (
        client.put(
            f"/api/v1/warehouses/{warehouse_id}", json={"capacity": 0}, headers=WRITER
        ).status_code
        == 422
    )
    assert client.get("/api/v1/ready").json()["database"] == "connected"


def test_order_failure_rolls_back_all_rows(client: TestClient, engine: Engine) -> None:
    vendor_id, _, product_id = catalog(client)
    body = {
        "order": {
            "vendor_id": vendor_id,
            "order_type": "purchase",
            "order_date": "2026-12-02",
        },
        "items": [{"product_id": product_id, "quantity": 2, "unit_price": "3.00"}],
    }
    created = client.post("/api/v1/orders", json=body, headers=WRITER)
    assert created.status_code == 201
    order_id = created.json()["data"]["order_id"]
    detail = client.get(f"/api/v1/orders/{order_id}", headers=READER).json()
    assert detail["data"]["total_amount"] == "6.00"
    assert len(detail["items"]) == 1
    body["items"].append({"product_id": 999999, "quantity": 1, "unit_price": "1.00"})
    assert client.post("/api/v1/orders", json=body, headers=WRITER).status_code == 409
    with engine.connect() as connection:
        assert (
            connection.execute(text("SELECT count(*) FROM ims.orders")).scalar_one()
            == 1
        )
        assert (
            connection.execute(
                text("SELECT count(*) FROM ims.order_items")
            ).scalar_one()
            == 1
        )


def test_header_only_legacy_payloads(client: TestClient, engine: Engine) -> None:
    vendor_id, warehouse_id, _ = catalog(client)
    order = client.post(
        "/api/v1/orders",
        json={
            "order": {
                "vendor_id": vendor_id,
                "order_type": "purchase",
                "order_date": "2026-12-02",
                "total_amount": "8.50",
            },
            "items": [],
        },
        headers=WRITER,
    )
    assert order.status_code == 201, order.text
    shipment = client.post(
        "/api/v1/shipments",
        json={
            "shipment": {"type": "outbound", "warehouse_id": warehouse_id},
            "items": [],
        },
        headers=WRITER,
    )
    assert shipment.status_code == 201, shipment.text
    with engine.connect() as connection:
        assert (
            connection.execute(text("SELECT total_amount FROM ims.orders")).scalar_one()
            == 8.50
        )
        assert (
            connection.execute(
                text("SELECT count(*) FROM ims.stock_movements")
            ).scalar_one()
            == 0
        )


def test_shipments_and_stock_changes_are_atomic(
    client: TestClient, engine: Engine
) -> None:
    _, warehouse_id, product_id = catalog(client)
    stock_path = f"/api/v1/products/{product_id}/stock"
    assert (
        client.post(
            stock_path,
            json={
                "warehouse_id": warehouse_id,
                "quantity": 5,
                "reason": "opening balance",
            },
            headers=WRITER,
        ).json()["data"]["current_stock"]
        == 5
    )
    inbound = {
        "shipment": {"type": "inbound", "warehouseId": warehouse_id},
        "items": [{"product_id": product_id, "quantity": 3, "unit_price": "2.00"}],
    }
    created = client.post("/api/v1/shipments", json=inbound, headers=WRITER)
    assert created.status_code == 201
    assert (
        len(
            client.get(
                f"/api/v1/shipments/{created.json()['data']['shipment_id']}",
                headers=READER,
            ).json()["items"]
        )
        == 1
    )
    outbound = {
        "shipment": {
            "type": "outbound",
            "warehouse_id": warehouse_id,
            "customer_name": "Test customer",
        },
        "items": [{"product_id": product_id, "quantity": 2}],
    }
    assert (
        client.post("/api/v1/shipments", json=outbound, headers=WRITER).status_code
        == 201
    )
    outbound["items"][0]["quantity"] = 20
    assert (
        client.post("/api/v1/shipments", json=outbound, headers=WRITER).status_code
        == 409
    )
    with engine.connect() as connection:
        assert (
            connection.execute(
                text("SELECT current_stock FROM ims.stock_levels")
            ).scalar_one()
            == 6
        )
        assert (
            connection.execute(
                text("SELECT current_utilization FROM ims.warehouses")
            ).scalar_one()
            == 6
        )
        assert (
            connection.execute(text("SELECT count(*) FROM ims.shipments")).scalar_one()
            == 2
        )
        assert (
            connection.execute(
                text("SELECT count(*) FROM ims.stock_movements")
            ).scalar_one()
            == 3
        )


def test_analytics_reports_do_not_duplicate_sales(
    client: TestClient, engine: Engine
) -> None:
    vendor_id, warehouse_id, product_id = catalog(client)
    assert (
        client.post(
            f"/api/v1/products/{product_id}/stock",
            json={"warehouse_id": warehouse_id, "quantity": 4, "reason": "opening"},
            headers=WRITER,
        ).status_code
        == 200
    )
    with engine.begin() as connection:
        connection.execute(
            text("""
            INSERT INTO ims.sales_history
                (product_id, warehouse_id, sale_date, quantity_sold, unit_price)
            VALUES (:product_id, :warehouse_id, current_date, 2, 3.00),
                   (:product_id, :warehouse_id, current_date, 1, 3.00)
        """),
            {"product_id": product_id, "warehouse_id": warehouse_id},
        )
    for path in (
        "low-stock",
        "vendor-performance",
        "warehouse-utilization",
        "demand-supply",
        "sales-trends",
        "top-products",
        "inventory-turnover",
        "dashboard",
    ):
        response = client.get(f"/api/v1/analytics/{path}", headers=READER)
        assert response.status_code == 200, (path, response.text)
        assert response.json()["success"] is True
    top = client.get("/api/v1/analytics/top-products", headers=READER).json()["data"]
    assert top[0]["total_quantity_sold"] == 3
    assert top[0]["total_revenue"] is None
    assert top[0]["sale_currency"] is None
    dashboard = client.get("/api/v1/analytics/dashboard", headers=READER).json()["data"]
    assert dashboard["top_products"][0]["total_revenue"] is None
    assert dashboard["summary_metrics"]["total_inventory_value"] == "Unavailable"
    vendor = client.get("/api/v1/analytics/vendor-performance", headers=READER).json()[
        "data"
    ]
    assert vendor[0]["vendor_id"] == vendor_id
    assert (
        client.get("/api/v1/analytics/top-products?limit=0", headers=READER).status_code
        == 422
    )


def test_forecast_generation_and_evaluation(client: TestClient, engine: Engine) -> None:
    _, warehouse_id, product_id = catalog(client)
    today = date.today()
    month_index = today.year * 12 + today.month - 1
    with engine.begin() as connection:
        for step in range(18):
            index = month_index - 17 + step
            sale_date = date(index // 12, index % 12 + 1, 1)
            connection.execute(
                text("""
                INSERT INTO ims.sales_history
                    (product_id, warehouse_id, sale_date, quantity_sold, unit_price)
                VALUES (:product_id, :warehouse_id, :sale_date, :quantity, 2.50)
            """),
                {
                    "product_id": product_id,
                    "warehouse_id": warehouse_id,
                    "sale_date": sale_date,
                    "quantity": 5 + step,
                },
            )
    payload = {
        "product_id": product_id,
        "warehouse_id": warehouse_id,
        "periods": 3,
        "method": "moving_average",
    }
    assert (
        client.post(
            "/api/v1/forecast/generate", json=payload, headers=READER
        ).status_code
        == 403
    )
    generated = client.post("/api/v1/forecast/generate", json=payload, headers=WRITER)
    assert generated.status_code == 200, generated.text
    assert len(generated.json()["data"]) == 3
    assert generated.json()["data"][0]["predicted_demand"] >= 0
    evaluated = client.post(
        "/api/v1/forecast/evaluate", json=payload | {"periods": 3}, headers=READER
    )
    assert evaluated.status_code == 422  # Evaluation contract has no periods field.
    payload.pop("periods")
    evaluated = client.post("/api/v1/forecast/evaluate", json=payload, headers=READER)
    assert evaluated.status_code == 200, evaluated.text
    assert evaluated.json()["data"]["mae"] >= 0


def test_readiness_reports_database_failure(client: TestClient) -> None:
    failed = create_engine(
        "postgresql+psycopg://invalid:invalid@127.0.0.1:1/none",
        connect_args={"connect_timeout": 1},
    )
    app.dependency_overrides[get_engine] = lambda: failed
    try:
        response = client.get("/api/v1/ready")
        assert response.status_code == 503
        assert response.json() == {"success": False, "error": "Database unavailable"}
        assert "invalid" not in response.text
    finally:
        failed.dispose()
