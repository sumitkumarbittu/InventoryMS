"""Atomic, auditable warehouse stock adjustments."""

from sqlalchemy import Connection, Engine, text


class StockAdjustmentRejected(ValueError):
    """The requested adjustment would violate an inventory constraint."""


def adjust_stock(
    engine: Engine, *, product_id: int, warehouse_id: int, delta: int, reason: str
) -> int:
    """Change an existing stock row and write a movement in one transaction.

    The warehouse row serializes concurrent adjustments for the same warehouse.
    Existing stock rows must be initialized explicitly by a product workflow.
    """
    with engine.begin() as connection:
        return adjust_stock_in_transaction(
            connection,
            product_id=product_id,
            warehouse_id=warehouse_id,
            delta=delta,
            reason=reason,
        )


def adjust_stock_in_transaction(
    connection: Connection,
    *,
    product_id: int,
    warehouse_id: int,
    delta: int,
    reason: str,
) -> int:
    """Join a larger order or shipment transaction without committing it."""
    if product_id <= 0 or warehouse_id <= 0 or delta == 0 or not reason.strip():
        raise ValueError("Positive IDs, nonzero delta, and a reason are required")
    capacity = connection.execute(
        text("""
                UPDATE ims.warehouses
                SET current_utilization = current_utilization + :delta,
                    updated_at = now()
                WHERE warehouse_id = :warehouse_id
                  AND current_utilization + :delta BETWEEN 0 AND capacity
                RETURNING current_utilization
            """),
        {"warehouse_id": warehouse_id, "delta": delta},
    ).scalar_one_or_none()
    if capacity is None:
        raise StockAdjustmentRejected("Warehouse missing or capacity exceeded")
    resulting_stock = connection.execute(
        text("""
                UPDATE ims.stock_levels
                SET current_stock = current_stock + :delta,
                    last_updated = now()
                WHERE product_id = :product_id AND warehouse_id = :warehouse_id
                  AND current_stock + :delta >= reserved_stock
                RETURNING current_stock
            """),
        {"product_id": product_id, "warehouse_id": warehouse_id, "delta": delta},
    ).scalar_one_or_none()
    if resulting_stock is None:
        raise StockAdjustmentRejected(
            "Stock row missing or insufficient available stock"
        )
    connection.execute(
        text("""
                INSERT INTO ims.stock_movements
                    (product_id, warehouse_id, delta, resulting_stock, reason)
                VALUES (:product_id, :warehouse_id, :delta, :resulting_stock, :reason)
            """),
        {
            "product_id": product_id,
            "warehouse_id": warehouse_id,
            "delta": delta,
            "resulting_stock": resulting_stock,
            "reason": reason.strip(),
        },
    )
    return int(resulting_stock)
