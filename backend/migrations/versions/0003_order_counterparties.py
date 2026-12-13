"""Represent sales customers without relabelling legacy suppliers.

Revision ID: 0003_order_counterparties
Revises: 0002_private_schema_indexes
Create Date: 2026-12-04
"""

from alembic import op

revision = "0003_order_counterparties"
down_revision = "0002_private_schema_indexes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE ims.orders ADD COLUMN customer_name varchar(255)")
    op.execute("ALTER TABLE ims.orders ADD COLUMN counterparty_status text NOT NULL DEFAULT 'verified'")
    op.execute("UPDATE ims.orders SET counterparty_status = 'legacy_unverified' WHERE order_type = 'sale'")
    op.execute("ALTER TABLE ims.orders ALTER COLUMN vendor_id DROP NOT NULL")
    op.execute("""
        ALTER TABLE ims.orders ADD CONSTRAINT ck_orders_counterparty CHECK (
            (order_type = 'purchase' AND vendor_id IS NOT NULL
                AND customer_name IS NULL AND counterparty_status = 'verified')
            OR (order_type = 'sale' AND vendor_id IS NULL
                AND customer_name IS NOT NULL AND length(trim(customer_name)) > 0
                AND counterparty_status = 'verified')
            OR (order_type = 'sale' AND vendor_id IS NOT NULL
                AND customer_name IS NULL AND counterparty_status = 'legacy_unverified')
        )
    """)


def downgrade() -> None:
    raise RuntimeError(
        "No automatic downgrade: preserve sales counterparty records and restore from a "
        "reviewed backup if rollback is required"
    )
