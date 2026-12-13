"""Small, identifier-allowlisted SQL helpers for typed API models."""

from collections.abc import Mapping
from typing import Any

from sqlalchemy import Connection, text

TABLES = {
    "vendors": (
        "vendor_id",
        frozenset(
            {
                "name",
                "contact_person",
                "email",
                "phone",
                "address",
                "rating",
                "product_categories",
                "payment_terms",
            }
        ),
    ),
    "warehouses": (
        "warehouse_id",
        frozenset(
            {
                "name",
                "location",
                "capacity",
                "address",
                "manager_name",
                "manager_contact",
            }
        ),
    ),
    "products": (
        "product_id",
        frozenset(
            {
                "name",
                "category",
                "description",
                "unit_price",
                "vendor_id",
                "sku",
                "unit_of_measure",
                "reorder_point",
                "is_perishable",
                "expiry_days",
            }
        ),
    ),
    "orders": (
        "order_id",
        frozenset(
            {
                "vendor_id",
                "order_type",
                "customer_name",
                "order_date",
                "expected_delivery",
                "status",
                "payment_terms",
                "payment_status",
                "notes",
                "total_amount",
            }
        ),
    ),
    "shipments": (
        "shipment_id",
        frozenset(
            {
                "type",
                "warehouse_id",
                "vendor_id",
                "customer_name",
                "carrier",
                "tracking_number",
                "status",
                "shipment_date",
                "expected_delivery",
                "actual_delivery",
                "notes",
                "total_value",
            }
        ),
    ),
}


def _columns(table: str, values: Mapping[str, Any]) -> str:
    if table not in TABLES or not values or set(values) - TABLES[table][1]:
        raise ValueError("Unsupported table or columns")
    return TABLES[table][0]


def insert_record(connection: Connection, table: str, values: Mapping[str, Any]) -> int:
    primary_key = _columns(table, values)
    fields = ", ".join(values)
    binds = ", ".join(f":{field}" for field in values)
    result = connection.execute(
        text(
            f"INSERT INTO ims.{table} ({fields}) VALUES ({binds}) RETURNING {primary_key}"
        ),
        dict(values),
    )
    return int(result.scalar_one())


def update_record(
    connection: Connection, table: str, record_id: int, values: Mapping[str, Any]
) -> bool:
    primary_key = _columns(table, values)
    clause = ", ".join(f"{field} = :{field}" for field in values)
    params = {**values, "record_id": record_id}
    result = connection.execute(
        text(
            f"UPDATE ims.{table} SET {clause}, updated_at = now() "
            f"WHERE {primary_key} = :record_id RETURNING {primary_key}"
        ),
        params,
    )
    return result.scalar_one_or_none() is not None


def select_record(
    connection: Connection, table: str, record_id: int
) -> dict[str, Any] | None:
    if table not in TABLES:
        raise ValueError("Unsupported table")
    primary_key = TABLES[table][0]
    row = (
        connection.execute(
            text(f"SELECT * FROM ims.{table} WHERE {primary_key} = :record_id"),
            {"record_id": record_id},
        )
        .mappings()
        .one_or_none()
    )
    return dict(row) if row is not None else None


def delete_record(connection: Connection, table: str, record_id: int) -> bool:
    if table not in {"vendors"}:
        raise ValueError("Deletion is not enabled for this table")
    primary_key = TABLES[table][0]
    result = connection.execute(
        text(
            f"DELETE FROM ims.{table} WHERE {primary_key} = :record_id "
            f"RETURNING {primary_key}"
        ),
        {"record_id": record_id},
    )
    return result.scalar_one_or_none() is not None


def fetch_rows(
    connection: Connection, query: str, params: Mapping[str, Any] | None = None
) -> list[dict[str, Any]]:
    """Execute a fixed application query and return mapping rows."""
    return [
        dict(row) for row in connection.execute(text(query), params or {}).mappings()
    ]
