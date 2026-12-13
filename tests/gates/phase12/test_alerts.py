"""Persistent stockout episodes against a disposable migrated PostgreSQL database."""

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from tests.gates.phase03.test_operations import client, engine  # noqa: F401
from tests.gates.phase05.test_identity import _header, _issue


def _stock_with_sales(connection, *, days: int, stock: int) -> tuple[int, int]:
    database_today = connection.execute(text("SELECT current_date")).scalar_one()
    product = connection.execute(text("""
        INSERT INTO ims.products (name, unit_price) VALUES ('Alert product', 2)
        RETURNING product_id
    """)).scalar_one()
    warehouse = connection.execute(text("""
        INSERT INTO ims.warehouses (name, location, capacity)
        VALUES ('Alert warehouse', 'Local', 100) RETURNING warehouse_id
    """)).scalar_one()
    connection.execute(text("""
        INSERT INTO ims.stock_levels (product_id, warehouse_id, current_stock)
        VALUES (:product, :warehouse, :stock)
    """), {"product": product, "warehouse": warehouse, "stock": stock})
    for index in range(days):
        connection.execute(text("""
            INSERT INTO ims.sales_history
                (product_id, warehouse_id, sale_date, quantity_sold, unit_price)
            VALUES (:product, :warehouse, :day, 5, 2)
        """), {"product": product, "warehouse": warehouse,
               "day": database_today - timedelta(days=index)})
    return product, warehouse


def test_persistent_alert_lifecycle_and_actor_audit(client: TestClient, engine: Engine):  # noqa: F811
    reader = _issue(engine, "alert-reader", "reader")
    writer = _issue(engine, "alert-writer", "writer")
    resolver = _issue(engine, "alert-resolver", "writer")
    with engine.begin() as connection:
        product, warehouse = _stock_with_sales(connection, days=7, stock=2)
    body = {"product_id": product, "warehouse_id": warehouse}
    assert client.get("/api/v1/alerts").status_code == 401
    assert client.post("/api/v1/alerts/evaluate", json=body, headers=_header(reader)).status_code == 403
    created = client.post("/api/v1/alerts/evaluate", json=body, headers=_header(writer))
    assert created.status_code == 200, created.text
    alert = created.json()["data"]
    assert alert["state"] == "created" and alert["status"] == "open" and alert["version"] == 1
    assert client.post("/api/v1/alerts/evaluate", json=body, headers=_header(writer)).json()["data"]["state"] == "existing"
    listed = client.get("/api/v1/alerts?state=open", headers=_header(reader))
    assert listed.status_code == 200 and len(listed.json()["data"]["items"]) == 1
    alert_id = alert["alert_id"]
    path = f"/api/v1/alerts/{alert_id}"
    assert client.post(f"{path}/acknowledge", json={"expected_version": 1},
                       headers=_header(reader)).status_code == 403
    assert client.post(f"{path}/resolve", json={"expected_version": 1},
                       headers=_header(writer)).status_code == 409
    acknowledged = client.post(f"{path}/acknowledge", json={"expected_version": 1},
                               headers=_header(writer))
    assert acknowledged.status_code == 200 and acknowledged.json()["data"]["version"] == 2
    assert client.post(f"{path}/acknowledge", json={"expected_version": 1},
                       headers=_header(writer)).status_code == 409
    resolved = client.post(f"{path}/resolve", json={"expected_version": 2},
                           headers=_header(resolver))
    assert resolved.status_code == 200 and resolved.json()["data"]["status"] == "resolved"
    with engine.connect() as connection:
        events = connection.execute(text("""
            SELECT actor_subject, action FROM ims.audit_events
            WHERE resource_id = :id ORDER BY event_id
        """), {"id": alert_id}).all()
        actors = connection.execute(text("""
            SELECT creator.subject, acknowledger.subject, resolver.subject
            FROM ims.predictive_alerts a
            JOIN ims.app_users creator ON creator.user_id = a.created_by
            JOIN ims.app_users acknowledger ON acknowledger.user_id = a.acknowledged_by
            JOIN ims.app_users resolver ON resolver.user_id = a.resolved_by
            WHERE a.alert_id = :id
        """), {"id": alert_id}).one()
    assert events == [("alert-writer", "predictive_alert.open"),
                      ("alert-writer", "predictive_alert.acknowledge"),
                      ("alert-resolver", "predictive_alert.resolve")]
    assert actors == ("alert-writer", "alert-writer", "alert-resolver")
    assert client.get("/api/v1/alerts?state=open", headers=_header(reader)).json()["data"]["items"] == []


def test_alert_requires_observed_history_and_risk(client: TestClient, engine: Engine):  # noqa: F811
    writer = _issue(engine, "history-writer", "writer")
    with engine.begin() as connection:
        product, warehouse = _stock_with_sales(connection, days=6, stock=1)
    body = {"product_id": product, "warehouse_id": warehouse}
    response = client.post("/api/v1/alerts/evaluate", json=body, headers=_header(writer))
    assert response.status_code == 200 and response.json()["data"]["state"] == "insufficient_history"
    with engine.begin() as connection:
        connection.execute(text("""
            INSERT INTO ims.sales_history
                (product_id, warehouse_id, sale_date, quantity_sold, unit_price)
            VALUES (:product, :warehouse, current_date - 6, 5, 2)
        """), {"product": product, "warehouse": warehouse})
        connection.execute(text("""
            UPDATE ims.stock_levels SET current_stock = 100
            WHERE product_id = :product AND warehouse_id = :warehouse
        """), {"product": product, "warehouse": warehouse})
    response = client.post("/api/v1/alerts/evaluate", json=body, headers=_header(writer))
    assert response.status_code == 200 and response.json()["data"]["state"] == "no_risk"
    assert client.post("/api/v1/alerts/evaluate", json={"product_id": 99999, "warehouse_id": warehouse},
                       headers=_header(writer)).status_code == 404
    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM ims.predictive_alerts")).scalar_one() == 0


def test_revoked_user_cannot_transition(client: TestClient, engine: Engine):  # noqa: F811
    import hashlib

    writer = _issue(engine, "revoked-alert-writer", "writer")
    with engine.begin() as connection:
        product, warehouse = _stock_with_sales(connection, days=7, stock=1)
    created = client.post("/api/v1/alerts/evaluate", json={"product_id": product,
                          "warehouse_id": warehouse}, headers=_header(writer))
    assert created.status_code == 200
    with engine.begin() as connection:
        connection.execute(text("UPDATE ims.access_tokens SET revoked_at = now() WHERE token_hash = :digest"),
                           {"digest": hashlib.sha256(writer.encode()).digest()})
    assert client.post(f"/api/v1/alerts/{created.json()['data']['alert_id']}/acknowledge",
                       json={"expected_version": 1}, headers=_header(writer)).status_code == 401
