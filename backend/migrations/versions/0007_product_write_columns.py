"""Constrain runtime product writes to implemented API fields.

Revision ID: 0007_product_write_columns
Revises: 0006_valuation_currency
"""

from alembic import op

revision = "0007_product_write_columns"
down_revision = "0006_valuation_currency"
branch_labels = None
depends_on = None

PRODUCT_INPUT_COLUMNS = """name, category, description, unit_price, vendor_id, sku,
    unit_of_measure, reorder_point, is_perishable, expiry_days"""


def upgrade() -> None:
    op.execute(f"""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ims_runtime') THEN
            REVOKE INSERT, UPDATE ON TABLE ims.products FROM ims_runtime;
            GRANT INSERT ({PRODUCT_INPUT_COLUMNS}) ON TABLE ims.products TO ims_runtime;
            GRANT UPDATE ({PRODUCT_INPUT_COLUMNS}, updated_at)
              ON TABLE ims.products TO ims_runtime;
          END IF;
        END $$
    """)


def downgrade() -> None:
    raise RuntimeError("Runtime permission rollback requires an approved security review")
