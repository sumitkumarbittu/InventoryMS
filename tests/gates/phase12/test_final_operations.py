"""Retain server-side list and sales-counterparty semantics at final acceptance."""

from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from tests.gates.phase03.test_operations import READER, client, engine  # noqa: F401


def test_server_list_pagination_sort_search_and_empty_page(client: TestClient, engine: Engine) -> None:  # noqa: F811
    with engine.begin() as connection:
        for name in ("Zulu", "Alpha", "Beta"):
            connection.execute(text("INSERT INTO ims.vendors (name) VALUES (:name)"), {"name": name})
    response = client.get("/api/v1/vendors?page_size=2&sort_by=name&direction=asc", headers=READER)
    assert response.status_code == 200
    assert [row["name"] for row in response.json()["data"]] == ["Alpha", "Beta"]
    assert response.json()["meta"]["total"] == 3
    second = client.get("/api/v1/vendors?page=2&page_size=2&sort_by=name", headers=READER)
    assert [row["name"] for row in second.json()["data"]] == ["Zulu"]
    empty = client.get("/api/v1/vendors?page=99&page_size=2", headers=READER)
    assert empty.json()["data"] == [] and empty.json()["meta"]["total"] == 3
    search = client.get("/api/v1/vendors?q=bet", headers=READER)
    assert [row["name"] for row in search.json()["data"]] == ["Beta"]
    assert client.get("/api/v1/vendors?sort_by=total_sales", headers=READER).status_code == 422


def test_sales_order_counterparty_does_not_claim_supplier_is_customer(client: TestClient, engine: Engine) -> None:  # noqa: F811
    with engine.begin() as connection:
        vendor = connection.execute(text("INSERT INTO ims.vendors (name) VALUES ('Historical supplier') RETURNING vendor_id")).scalar_one()
        connection.execute(text("""
            INSERT INTO ims.orders (vendor_id, order_type, order_date, total_amount, counterparty_status)
            VALUES (:vendor, 'sale', current_date, 10, 'legacy_unverified')
        """), {"vendor": vendor})
    response = client.get("/api/v1/orders", headers=READER)
    assert response.status_code == 200
    row = response.json()["data"][0]
    assert row["counterparty_name"] != "Historical supplier"
    assert row["counterparty_status"] == "legacy_unverified"
