"""Record valuation currency without assigning one to historical rows.

Revision ID: 0006_valuation_currency
Revises: 0005_predictive_alerts
"""

from alembic import op

revision = "0006_valuation_currency"
down_revision = "0005_predictive_alerts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE ims.products ADD COLUMN unit_cost numeric(12,2)")
    op.execute("ALTER TABLE ims.products ADD COLUMN cost_currency varchar(3)")
    op.execute("ALTER TABLE ims.sales_history ADD COLUMN sale_currency varchar(3)")
    op.execute("ALTER TABLE ims.products ADD CONSTRAINT ck_products_cost CHECK (unit_cost IS NULL OR unit_cost >= 0)")
    op.execute("ALTER TABLE ims.products ADD CONSTRAINT ck_products_cost_currency CHECK (cost_currency IS NULL OR cost_currency ~ '^[A-Z]{3}$')")
    op.execute("ALTER TABLE ims.sales_history ADD CONSTRAINT ck_sales_currency CHECK (sale_currency IS NULL OR sale_currency ~ '^[A-Z]{3}$')")


def downgrade() -> None:
    raise RuntimeError("Valuation metadata must be preserved; use reviewed backup recovery")
