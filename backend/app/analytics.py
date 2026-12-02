"""Read-only analytics routes over the native inventory schema."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import Engine

from backend.app.auth import require_reader
from backend.app.db_ops import fetch_rows
from backend.app.deps import get_engine

router = APIRouter(prefix="/api/v1/analytics", dependencies=[Depends(require_reader)])
Database = Annotated[Engine, Depends(get_engine)]
Months = Annotated[int, Query(ge=1, le=60)]


def _query(engine: Engine, sql: str, **params: Any) -> list[dict[str, Any]]:
    with engine.connect() as connection:
        return fetch_rows(connection, sql, params)


def low_stock(engine: Engine) -> list[dict[str, Any]]:
    return _query(
        engine,
        """
        SELECT l.*, p.sku, v.email vendor_email, v.phone vendor_phone,
               CASE WHEN l.current_stock = 0 THEN 'Out of Stock'
                    WHEN l.current_stock <= l.reorder_point * 0.5 THEN 'Critical'
                    ELSE 'Low' END alert_level,
               round(l.current_stock::numeric / NULLIF(l.reorder_point, 0) * 100, 2)
                   stock_percentage
        FROM ims.low_stock_products l
        JOIN ims.products p USING (product_id)
        LEFT JOIN ims.vendors v ON p.vendor_id = v.vendor_id
        ORDER BY l.current_stock - l.reorder_point, l.name
    """,
    )


def vendor_performance(engine: Engine, months: int) -> list[dict[str, Any]]:
    return _query(
        engine,
        """
        SELECT v.vendor_id, v.name vendor_name, v.rating,
               COALESCE(o.total_orders, 0) total_orders,
               COALESCE(o.total_sales, 0) total_sales,
               COALESCE(o.avg_order_value, 0) avg_order_value,
               COALESCE(o.delivered_orders, 0) delivered_orders,
               COALESCE(o.cancelled_orders, 0) cancelled_orders,
               COALESCE(p.product_count, 0) product_count,
               round(o.delivered_orders::numeric / NULLIF(o.total_orders, 0) * 100, 2)
                   delivery_rate
        FROM ims.vendors v
        LEFT JOIN (
            SELECT vendor_id, count(*) total_orders, sum(total_amount) total_sales,
                   avg(total_amount) avg_order_value,
                   count(*) FILTER (WHERE status = 'delivered') delivered_orders,
                   count(*) FILTER (WHERE status = 'cancelled') cancelled_orders
            FROM ims.orders
            WHERE order_date >= current_date - make_interval(months => :months)
            GROUP BY vendor_id
        ) o USING (vendor_id)
        LEFT JOIN (SELECT vendor_id, count(*) product_count FROM ims.products
                   GROUP BY vendor_id) p USING (vendor_id)
        ORDER BY total_sales DESC, v.vendor_id
    """,
        months=months,
    )


def warehouse_utilization(engine: Engine) -> list[dict[str, Any]]:
    return _query(
        engine,
        """
        SELECT w.warehouse_id, w.name warehouse_name, w.location, w.capacity,
               w.current_utilization,
               round(w.current_utilization::numeric / w.capacity * 100, 2)
                   utilization_percentage,
               COALESCE(s.unique_products, 0) unique_products,
               COALESCE(s.total_stock, 0) total_stock,
               COALESCE(s.avg_stock_per_product, 0) avg_stock_per_product,
               CASE WHEN w.current_utilization::numeric / w.capacity > 0.9 THEN 'Critical'
                    WHEN w.current_utilization::numeric / w.capacity > 0.8 THEN 'High'
                    WHEN w.current_utilization::numeric / w.capacity > 0.6 THEN 'Medium'
                    ELSE 'Low' END utilization_status
        FROM ims.warehouses w
        LEFT JOIN (
            SELECT warehouse_id, count(*) unique_products, sum(current_stock) total_stock,
                   avg(current_stock) avg_stock_per_product
            FROM ims.stock_levels GROUP BY warehouse_id
        ) s USING (warehouse_id)
        ORDER BY utilization_percentage DESC, w.warehouse_id
    """,
    )


def demand_supply(engine: Engine, months: int) -> list[dict[str, Any]]:
    return _query(
        engine,
        """
        SELECT p.product_id, p.name product_name, p.category,
               COALESCE(st.total_current_stock, 0) total_current_stock,
               p.reorder_point total_reorder_point,
               COALESCE(d.total_demand, 0) total_demand,
               COALESCE(d.avg_monthly_demand, 0) avg_monthly_demand,
               COALESCE(s.total_supply, 0) total_supply,
               CASE WHEN COALESCE(d.total_demand, 0) = 0 THEN 0
                    ELSE round(COALESCE(s.total_supply, 0)::numeric /
                               d.total_demand * 100, 2) END supply_demand_ratio,
               CASE WHEN COALESCE(st.total_current_stock, 0) = 0 THEN 'Out of Stock'
                    WHEN st.total_current_stock < COALESCE(d.avg_monthly_demand, 0)
                         THEN 'Understocked'
                    WHEN st.total_current_stock > COALESCE(d.avg_monthly_demand, 0) * 2
                         THEN 'Overstocked'
                    ELSE 'Balanced' END stock_status
        FROM ims.products p
        LEFT JOIN (SELECT product_id, sum(current_stock) total_current_stock
                   FROM ims.stock_levels GROUP BY product_id) st USING (product_id)
        LEFT JOIN (SELECT product_id, sum(quantity_sold) total_demand,
                          sum(quantity_sold)::numeric / :months avg_monthly_demand
                   FROM ims.sales_history
                   WHERE sale_date >= current_date - make_interval(months => :months)
                   GROUP BY product_id) d USING (product_id)
        LEFT JOIN (SELECT i.product_id, sum(i.quantity) total_supply
                   FROM ims.shipment_items i JOIN ims.shipments s USING (shipment_id)
                   WHERE s.type = 'inbound' AND s.shipment_date >=
                         current_date - make_interval(months => :months)
                   GROUP BY i.product_id) s USING (product_id)
        WHERE COALESCE(st.total_current_stock, 0) > 0
           OR COALESCE(d.total_demand, 0) > 0
        ORDER BY total_demand DESC, p.product_id
    """,
        months=months,
    )


def sales_trends(engine: Engine, months: int) -> list[dict[str, Any]]:
    return _query(
        engine,
        """
        SELECT to_char(h.sale_date, 'YYYY-MM') AS "month", p.category,
               count(DISTINCT h.product_id) products_sold,
               sum(h.quantity_sold) total_quantity,
               sum(h.total_revenue) total_revenue,
               avg(h.quantity_sold) avg_quantity_per_sale,
               avg(h.unit_price) avg_unit_price
        FROM ims.sales_history h JOIN ims.products p USING (product_id)
        WHERE h.sale_date >= current_date - make_interval(months => :months)
        GROUP BY to_char(h.sale_date, 'YYYY-MM'), p.category
        ORDER BY "month", p.category
    """,
        months=months,
    )


def top_products(engine: Engine, months: int, limit: int) -> list[dict[str, Any]]:
    return _query(
        engine,
        """
        SELECT p.product_id, p.name product_name, p.category, p.sku,
               h.total_quantity_sold, h.total_revenue, h.avg_unit_price,
               h.days_sold, round(h.total_quantity_sold::numeric /
                                   NULLIF(h.days_sold, 0), 2) avg_daily_sales,
               COALESCE(s.current_stock, 0) current_stock, p.reorder_point
        FROM ims.products p
        JOIN (SELECT product_id, sum(quantity_sold) total_quantity_sold,
                     sum(total_revenue) total_revenue, avg(unit_price) avg_unit_price,
                     count(DISTINCT sale_date) days_sold
              FROM ims.sales_history
              WHERE sale_date >= current_date - make_interval(months => :months)
              GROUP BY product_id) h USING (product_id)
        LEFT JOIN (SELECT product_id, sum(current_stock) current_stock
                   FROM ims.stock_levels GROUP BY product_id) s USING (product_id)
        ORDER BY h.total_revenue DESC, p.product_id LIMIT :limit
    """,
        months=months,
        limit=limit,
    )


def inventory_turnover(engine: Engine, months: int) -> list[dict[str, Any]]:
    return _query(
        engine,
        """
        SELECT p.product_id, p.name product_name, p.category,
               h.total_sales, COALESCE(s.avg_inventory, 0) avg_inventory,
               round(h.total_sales::numeric / NULLIF(s.avg_inventory, 0), 2)
                   turnover_rate,
               round(365 * COALESCE(s.avg_inventory, 0) /
                     NULLIF(h.total_sales, 0), 0) days_in_inventory
        FROM ims.products p
        JOIN (SELECT product_id, sum(quantity_sold) total_sales
              FROM ims.sales_history
              WHERE sale_date >= current_date - make_interval(months => :months)
              GROUP BY product_id) h USING (product_id)
        LEFT JOIN (SELECT product_id, avg(current_stock) avg_inventory
                   FROM ims.stock_levels GROUP BY product_id) s USING (product_id)
        WHERE h.total_sales > 0 ORDER BY turnover_rate DESC NULLS LAST
    """,
        months=months,
    )


def cost_analysis(engine: Engine, months: int) -> list[dict[str, Any]]:
    return _query(engine, """
        SELECT p.product_id, p.name product_name, p.category, p.unit_price,
               s.total_stock, s.total_stock * p.unit_price total_value,
               COALESCE(h.avg_selling_price, 0) avg_selling_price,
               COALESCE(h.avg_selling_price - p.unit_price, 0) avg_profit_per_unit,
               CASE WHEN p.unit_price = 0 THEN 0
                    ELSE round((COALESCE(h.avg_selling_price, 0) - p.unit_price)
                               / p.unit_price * 100, 2) END profit_margin_percent
        FROM ims.products p
        JOIN (SELECT product_id, sum(current_stock) total_stock
              FROM ims.stock_levels GROUP BY product_id) s USING (product_id)
        LEFT JOIN (SELECT product_id, avg(unit_price) avg_selling_price
                   FROM ims.sales_history
                   WHERE sale_date >= current_date - make_interval(months => :months)
                   GROUP BY product_id) h USING (product_id)
        WHERE s.total_stock > 0 ORDER BY total_value DESC
    """, months=months)


def shipment_performance(engine: Engine, months: int) -> list[dict[str, Any]]:
    return _query(engine, """
        SELECT s.shipment_id, s.type, s.status, w.name warehouse_name,
               v.name vendor_name, s.shipment_date, s.expected_delivery,
               s.actual_delivery,
               s.actual_delivery - s.expected_delivery delivery_delay_days,
               COALESCE(i.item_count, 0) item_count,
               COALESCE(i.total_value, 0) total_value, s.carrier
        FROM ims.shipments s
        JOIN ims.warehouses w USING (warehouse_id)
        LEFT JOIN ims.vendors v USING (vendor_id)
        LEFT JOIN (SELECT shipment_id, count(*) item_count,
                          sum(total_price) total_value
                   FROM ims.shipment_items GROUP BY shipment_id) i USING (shipment_id)
        WHERE s.shipment_date >= current_date - make_interval(months => :months)
        ORDER BY s.shipment_date DESC, s.shipment_id DESC
    """, months=months)


@router.get("/low-stock")
def low_stock_route(engine: Database) -> dict[str, Any]:
    return {"success": True, "data": low_stock(engine)}


@router.get("/vendor-performance")
def vendor_performance_route(engine: Database, months: Months = 12) -> dict[str, Any]:
    return {"success": True, "data": vendor_performance(engine, months)}


@router.get("/warehouse-utilization")
def warehouse_utilization_route(engine: Database) -> dict[str, Any]:
    return {"success": True, "data": warehouse_utilization(engine)}


@router.get("/demand-supply")
def demand_supply_route(engine: Database, months: Months = 6) -> dict[str, Any]:
    return {"success": True, "data": demand_supply(engine, months)}


@router.get("/sales-trends")
def sales_trends_route(engine: Database, months: Months = 12) -> dict[str, Any]:
    return {"success": True, "data": sales_trends(engine, months)}


@router.get("/top-products")
def top_products_route(
    engine: Database,
    months: Months = 6,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict[str, Any]:
    return {"success": True, "data": top_products(engine, months, limit)}


@router.get("/inventory-turnover")
def inventory_turnover_route(engine: Database, months: Months = 12) -> dict[str, Any]:
    return {"success": True, "data": inventory_turnover(engine, months)}


@router.get("/dashboard")
def dashboard_route(engine: Database) -> dict[str, Any]:
    low = low_stock(engine)
    vendors = vendor_performance(engine, 6)
    warehouses = warehouse_utilization(engine)
    top = top_products(engine, 6, 10)
    turnover = inventory_turnover(engine, 12)
    costs = cost_analysis(engine, 6)
    shipments = shipment_performance(engine, 6)
    value = _query(
        engine,
        """
        SELECT COALESCE(sum(s.current_stock * p.unit_price), 0) total_inventory_value
        FROM ims.stock_levels s JOIN ims.products p USING (product_id)
    """,
    )[0]["total_inventory_value"]
    summary = {
        "total_inventory_value": value,
        "low_stock_count": len(low),
        "avg_warehouse_utilization": (
            sum(w["utilization_percentage"] for w in warehouses) / len(warehouses)
            if warehouses
            else 0
        ),
        "total_products": _query(engine, "SELECT count(*) n FROM ims.products")[0]["n"],
        "critical_warehouses": sum(
            1 for w in warehouses if w["utilization_percentage"] > 90
        ),
    }
    return {
        "success": True,
        "data": {
            "low_stock_alerts": low,
            "vendor_performance": vendors,
            "warehouse_utilization": warehouses,
            "top_products": top,
            "inventory_turnover": turnover,
        "cost_analysis": costs,
        "shipment_performance": shipments,
            "summary_metrics": summary,
        },
    }
