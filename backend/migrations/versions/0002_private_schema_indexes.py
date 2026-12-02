"""Index foreign keys and run private views with invoker privileges.

Revision ID: 0002_private_schema_indexes
Revises: 0001_native_inventory
Create Date: 2026-12-02
"""
from alembic import op

revision = "0002_private_schema_indexes"
down_revision = "0001_native_inventory"
branch_labels = None
depends_on = None

INDEXES = (
    "ix_shipments_warehouse", "ix_shipments_vendor",
    "ix_shipment_items_shipment", "ix_shipment_items_product",
    "ix_order_items_order", "ix_order_items_product",
    "ix_forecasting_warehouse", "ix_sales_history_product",
    "ix_sales_history_warehouse", "ix_stock_movements_warehouse",
)


def upgrade() -> None:
    for name, table, column in (
        ("ix_shipments_warehouse", "shipments", "warehouse_id"),
        ("ix_shipments_vendor", "shipments", "vendor_id"),
        ("ix_shipment_items_shipment", "shipment_items", "shipment_id"),
        ("ix_shipment_items_product", "shipment_items", "product_id"),
        ("ix_order_items_order", "order_items", "order_id"),
        ("ix_order_items_product", "order_items", "product_id"),
        ("ix_forecasting_warehouse", "forecasting_data", "warehouse_id"),
        ("ix_sales_history_product", "sales_history", "product_id"),
        ("ix_sales_history_warehouse", "sales_history", "warehouse_id"),
        ("ix_stock_movements_warehouse", "stock_movements", "warehouse_id"),
    ):
        op.create_index(name, table, [column], schema="ims")
    op.execute("ALTER VIEW ims.low_stock_products SET (security_invoker = true)")
    op.execute("ALTER VIEW ims.warehouse_utilization SET (security_invoker = true)")


def downgrade() -> None:
    op.execute("ALTER VIEW ims.low_stock_products RESET (security_invoker)")
    op.execute("ALTER VIEW ims.warehouse_utilization RESET (security_invoker)")
    for name in reversed(INDEXES):
        op.drop_index(name, schema="ims")
