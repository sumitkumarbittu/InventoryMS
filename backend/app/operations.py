"""Inventory routes backed by transactional PostgreSQL operations."""

from collections.abc import Mapping
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError

from backend.app.auth import require_reader, require_writer
from backend.app.db_ops import (
    delete_record,
    insert_record,
    select_record,
    update_record,
)
from backend.app.deps import get_engine
from backend.app.schemas import (
    OrderCreate,
    ProductCreate,
    ProductUpdate,
    ShipmentCreate,
    StockChange,
    VendorCreate,
    VendorUpdate,
    WarehouseCreate,
    WarehouseUpdate,
)
from backend.db.stock import StockAdjustmentRejected, adjust_stock_in_transaction

router = APIRouter(prefix="/api/v1", dependencies=[Depends(require_reader)])
Database = Annotated[Engine, Depends(get_engine)]
Writer = Annotated[str, Depends(require_writer)]


def _rows(
    engine: Engine, query: str, params: Mapping[str, Any] | None = None
) -> list[dict[str, Any]]:
    with engine.connect() as connection:
        result = connection.execute(text(query), params or {})
        return [dict(row) for row in result.mappings()]


def _detail(engine: Engine, table: str, record_id: int) -> dict[str, Any]:
    with engine.connect() as connection:
        result = select_record(connection, table, record_id)
    if result is None:
        raise HTTPException(404, f"{table[:-1].title()} not found")
    return result


def _conflict(exc: Exception) -> HTTPException:
    if isinstance(exc, StockAdjustmentRejected):
        return HTTPException(409, str(exc))
    return HTTPException(409, "Inventory constraint rejected the operation")


@router.get("/vendors", tags=["vendors"])
def list_vendors(engine: Database) -> dict[str, Any]:
    rows = _rows(
        engine,
        """
        SELECT v.*, COALESCE(p.product_count, 0) AS product_count,
               COALESCE(o.order_count, 0) AS order_count,
               COALESCE(o.total_sales, 0) AS total_sales
        FROM ims.vendors v
        LEFT JOIN (SELECT vendor_id, count(*) product_count FROM ims.products
                   GROUP BY vendor_id) p USING (vendor_id)
        LEFT JOIN (SELECT vendor_id, count(*) order_count,
                          sum(total_amount) total_sales FROM ims.orders
                   GROUP BY vendor_id) o USING (vendor_id)
        ORDER BY v.name
    """,
    )
    return {"success": True, "data": rows}


@router.get("/vendors/{vendor_id}", tags=["vendors"])
def get_vendor(vendor_id: int, engine: Database) -> dict[str, Any]:
    vendor = _detail(engine, "vendors", vendor_id)
    performance = _rows(
        engine,
        """
        SELECT count(*) total_orders, COALESCE(sum(total_amount), 0) total_sales,
               COALESCE(avg(total_amount), 0) avg_order_value
        FROM ims.orders WHERE vendor_id = :vendor_id
    """,
        {"vendor_id": vendor_id},
    )[0]
    return {"success": True, "data": vendor, "performance": performance}


@router.post("/vendors", status_code=201, tags=["vendors"])
def create_vendor(
    body: VendorCreate, engine: Database, _role: Writer
) -> dict[str, Any]:
    try:
        with engine.begin() as connection:
            record_id = insert_record(
                connection, "vendors", body.model_dump(exclude_unset=True)
            )
    except IntegrityError as exc:
        raise _conflict(exc) from exc
    return {"success": True, "data": {"vendor_id": record_id}}


@router.put("/vendors/{vendor_id}", tags=["vendors"])
def update_vendor(
    vendor_id: int, body: VendorUpdate, engine: Database, _role: Writer
) -> dict[str, Any]:
    values = body.model_dump(exclude_unset=True)
    if not values:
        raise HTTPException(422, "At least one field is required")
    try:
        with engine.begin() as connection:
            changed = update_record(connection, "vendors", vendor_id, values)
    except IntegrityError as exc:
        raise _conflict(exc) from exc
    if not changed:
        raise HTTPException(404, "Vendor not found")
    return {"success": True, "message": "Vendor updated successfully"}


@router.delete("/vendors/{vendor_id}", tags=["vendors"])
def remove_vendor(vendor_id: int, engine: Database, _role: Writer) -> dict[str, Any]:
    try:
        with engine.begin() as connection:
            deleted = delete_record(connection, "vendors", vendor_id)
    except IntegrityError as exc:
        raise _conflict(exc) from exc
    if not deleted:
        raise HTTPException(404, "Vendor not found")
    return {"success": True, "message": "Vendor deleted successfully"}


@router.get("/warehouses", tags=["warehouses"])
def list_warehouses(engine: Database) -> dict[str, Any]:
    return {
        "success": True,
        "data": _rows(
            engine,
            """
        SELECT w.*, round(w.current_utilization::numeric / w.capacity * 100, 2)
               AS utilization_percentage
        FROM ims.warehouses w ORDER BY w.name
    """,
        ),
    }


@router.get("/warehouses/{warehouse_id}", tags=["warehouses"])
def get_warehouse(warehouse_id: int, engine: Database) -> dict[str, Any]:
    return {"success": True, "data": _detail(engine, "warehouses", warehouse_id)}


@router.post("/warehouses", status_code=201, tags=["warehouses"])
def create_warehouse(
    body: WarehouseCreate, engine: Database, _role: Writer
) -> dict[str, Any]:
    try:
        with engine.begin() as connection:
            record_id = insert_record(
                connection, "warehouses", body.model_dump(exclude_unset=True)
            )
    except IntegrityError as exc:
        raise _conflict(exc) from exc
    return {"success": True, "data": {"warehouse_id": record_id}}


@router.put("/warehouses/{warehouse_id}", tags=["warehouses"])
def update_warehouse(
    warehouse_id: int, body: WarehouseUpdate, engine: Database, _role: Writer
) -> dict[str, Any]:
    values = body.model_dump(exclude_unset=True)
    if not values:
        raise HTTPException(422, "At least one field is required")
    try:
        with engine.begin() as connection:
            changed = update_record(connection, "warehouses", warehouse_id, values)
    except IntegrityError as exc:
        raise _conflict(exc) from exc
    if not changed:
        raise HTTPException(404, "Warehouse not found")
    return {"success": True, "message": "Warehouse updated successfully"}


@router.get("/products", tags=["products"])
def list_products(engine: Database) -> dict[str, Any]:
    return {
        "success": True,
        "data": _rows(
            engine,
            """
        SELECT p.*, v.name vendor_name, s.stock_by_warehouse
        FROM ims.products p
        LEFT JOIN ims.vendors v USING (vendor_id)
        LEFT JOIN (
            SELECT sl.product_id,
                   string_agg(w.name || ':' || sl.current_stock::text, ';'
                              ORDER BY w.name) stock_by_warehouse
            FROM ims.stock_levels sl JOIN ims.warehouses w USING (warehouse_id)
            GROUP BY sl.product_id
        ) s USING (product_id)
        ORDER BY p.name
    """,
        ),
    }


@router.get("/products/{product_id}", tags=["products"])
def get_product(product_id: int, engine: Database) -> dict[str, Any]:
    return {"success": True, "data": _detail(engine, "products", product_id)}


@router.post("/products", status_code=201, tags=["products"])
def create_product(
    body: ProductCreate, engine: Database, _role: Writer
) -> dict[str, Any]:
    try:
        with engine.begin() as connection:
            record_id = insert_record(
                connection, "products", body.model_dump(exclude_unset=True)
            )
    except IntegrityError as exc:
        raise _conflict(exc) from exc
    return {"success": True, "data": {"product_id": record_id}}


@router.put("/products/{product_id}", tags=["products"])
def update_product(
    product_id: int, body: ProductUpdate, engine: Database, _role: Writer
) -> dict[str, Any]:
    values = body.model_dump(exclude_unset=True)
    if not values:
        raise HTTPException(422, "At least one field is required")
    try:
        with engine.begin() as connection:
            changed = update_record(connection, "products", product_id, values)
    except IntegrityError as exc:
        raise _conflict(exc) from exc
    if not changed:
        raise HTTPException(404, "Product not found")
    return {"success": True, "message": "Product updated successfully"}


@router.post("/products/{product_id}/stock", tags=["stock"])
def change_stock(
    product_id: int, body: StockChange, engine: Database, _role: Writer
) -> dict[str, Any]:
    delta = body.quantity if body.operation == "add" else -body.quantity
    try:
        with engine.begin() as connection:
            if delta > 0:
                connection.execute(
                    text("""
                    INSERT INTO ims.stock_levels (product_id, warehouse_id)
                    VALUES (:product_id, :warehouse_id)
                    ON CONFLICT (product_id, warehouse_id) DO NOTHING
                """),
                    {"product_id": product_id, "warehouse_id": body.warehouse_id},
                )
            stock = adjust_stock_in_transaction(
                connection,
                product_id=product_id,
                warehouse_id=body.warehouse_id,
                delta=delta,
                reason=body.reason,
            )
    except (IntegrityError, StockAdjustmentRejected) as exc:
        raise _conflict(exc) from exc
    return {"success": True, "data": {"current_stock": stock}}


@router.get("/orders", tags=["orders"])
def list_orders(engine: Database) -> dict[str, Any]:
    return {
        "success": True,
        "data": _rows(
            engine,
            """
        SELECT o.*, v.name vendor_name, COALESCE(i.item_count, 0) item_count,
               COALESCE(i.calculated_total, 0) calculated_total
        FROM ims.orders o JOIN ims.vendors v USING (vendor_id)
        LEFT JOIN (SELECT order_id, count(*) item_count, sum(total_price)
                          calculated_total FROM ims.order_items GROUP BY order_id)
             i USING (order_id)
        ORDER BY o.order_date DESC, o.order_id DESC
    """,
        ),
    }


@router.get("/orders/{order_id}", tags=["orders"])
def get_order(order_id: int, engine: Database) -> dict[str, Any]:
    order = _detail(engine, "orders", order_id)
    items = _rows(
        engine,
        """
        SELECT i.*, p.name product_name, p.sku
        FROM ims.order_items i JOIN ims.products p USING (product_id)
        WHERE i.order_id = :record_id ORDER BY i.item_id
    """,
        {"record_id": order_id},
    )
    return {"success": True, "data": order, "items": items}


@router.post("/orders", status_code=201, tags=["orders"])
def create_order(body: OrderCreate, engine: Database, _role: Writer) -> dict[str, Any]:
    total = (
        sum((item.quantity * item.unit_price for item in body.items), Decimal(0))
        if body.items
        else body.order.total_amount or Decimal(0)
    )
    try:
        with engine.begin() as connection:
            order_id = insert_record(
                connection,
                "orders",
                {
                    **body.order.model_dump(exclude_unset=True),
                    "total_amount": total,
                },
            )
            for item in body.items:
                connection.execute(
                    text("""
                    INSERT INTO ims.order_items (order_id, product_id, quantity, unit_price)
                    VALUES (:order_id, :product_id, :quantity, :unit_price)
                """),
                    {**item.model_dump(), "order_id": order_id},
                )
    except IntegrityError as exc:
        raise _conflict(exc) from exc
    return {"success": True, "data": {"order_id": order_id}}


@router.get("/shipments", tags=["shipments"])
def list_shipments(engine: Database) -> dict[str, Any]:
    return {
        "success": True,
        "data": _rows(
            engine,
            """
        SELECT s.*, w.name warehouse_name, v.name vendor_name,
               COALESCE(i.item_count, 0) item_count
        FROM ims.shipments s JOIN ims.warehouses w USING (warehouse_id)
        LEFT JOIN ims.vendors v USING (vendor_id)
        LEFT JOIN (SELECT shipment_id, count(*) item_count
                   FROM ims.shipment_items GROUP BY shipment_id)
             i USING (shipment_id)
        ORDER BY s.shipment_date DESC NULLS LAST, s.shipment_id DESC
    """,
        ),
    }


@router.get("/shipments/{shipment_id}", tags=["shipments"])
def get_shipment(shipment_id: int, engine: Database) -> dict[str, Any]:
    shipment = _detail(engine, "shipments", shipment_id)
    items = _rows(
        engine,
        """
        SELECT i.*, p.name product_name, p.sku
        FROM ims.shipment_items i JOIN ims.products p USING (product_id)
        WHERE i.shipment_id = :record_id ORDER BY i.item_id
    """,
        {"record_id": shipment_id},
    )
    return {"success": True, "data": shipment, "items": items}


@router.post("/shipments", status_code=201, tags=["shipments"])
def create_shipment(
    body: ShipmentCreate, engine: Database, _role: Writer
) -> dict[str, Any]:
    total = sum(
        (
            item.quantity * item.unit_price
            for item in body.items
            if item.unit_price is not None
        ),
        Decimal(0),
    )
    delta_sign = 1 if body.shipment.type == "inbound" else -1
    try:
        with engine.begin() as connection:
            shipment_id = insert_record(
                connection,
                "shipments",
                {
                    **body.shipment.model_dump(exclude_unset=True),
                    "total_value": total,
                },
            )
            for item in body.items:
                connection.execute(
                    text("""
                    INSERT INTO ims.shipment_items
                        (shipment_id, product_id, quantity, unit_price)
                    VALUES (:shipment_id, :product_id, :quantity, :unit_price)
                """),
                    {**item.model_dump(), "shipment_id": shipment_id},
                )
                if delta_sign > 0:
                    connection.execute(
                        text("""
                        INSERT INTO ims.stock_levels (product_id, warehouse_id)
                        VALUES (:product_id, :warehouse_id)
                        ON CONFLICT (product_id, warehouse_id) DO NOTHING
                    """),
                        {
                            "product_id": item.product_id,
                            "warehouse_id": body.shipment.warehouse_id,
                        },
                    )
                adjust_stock_in_transaction(
                    connection,
                    product_id=item.product_id,
                    warehouse_id=body.shipment.warehouse_id,
                    delta=delta_sign * item.quantity,
                    reason=f"shipment:{shipment_id}",
                )
    except (IntegrityError, StockAdjustmentRejected) as exc:
        raise _conflict(exc) from exc
    return {"success": True, "data": {"shipment_id": shipment_id}}
