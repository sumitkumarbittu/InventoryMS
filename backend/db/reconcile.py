"""Read-only row-count reconciliation for known inventory tables."""
from collections.abc import Mapping

from sqlalchemy import Connection, text

TABLES = (
    "vendors", "warehouses", "products", "stock_levels", "shipments",
    "shipment_items", "orders", "order_items", "forecasting_data", "sales_history",
)


def row_counts(connection: Connection, schema: str) -> dict[str, int]:
    if schema not in {"public", "ims"}:
        raise ValueError("Only the known public and ims schemas may be counted")
    return {
        table: int(connection.execute(text(f"SELECT count(*) FROM {schema}.{table}")).scalar_one())
        for table in TABLES
    }


def count_differences(source: Mapping[str, int], target: Mapping[str, int]) -> dict[str, tuple[int, int]]:
    if set(source) != set(TABLES) or set(target) != set(TABLES):
        raise ValueError("Both inputs must cover every baseline table")
    return {table: (source[table], target[table]) for table in TABLES if source[table] != target[table]}
