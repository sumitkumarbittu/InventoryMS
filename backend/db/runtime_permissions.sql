-- Apply once as the migration administrator after inspecting existing roles and ACLs.
-- The login receives no password here; provision one outside Git before using it.
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ims_runtime') THEN
        RAISE EXCEPTION 'ims_runtime already exists; inspect before changing grants';
    END IF;
    CREATE ROLE ims_runtime LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE
        NOREPLICATION NOBYPASSRLS PASSWORD NULL;
END $$;

GRANT USAGE ON SCHEMA ims TO ims_runtime;

-- Runtime can verify credentials and manage sessions; password provisioning is admin-only.
GRANT SELECT ON TABLE ims.app_users, ims.password_credentials, ims.app_sessions TO ims_runtime;
GRANT UPDATE (failed_attempts, retry_after) ON TABLE ims.password_credentials TO ims_runtime;
GRANT INSERT ON TABLE ims.app_sessions TO ims_runtime;
GRANT UPDATE (revoked_at) ON TABLE ims.app_sessions TO ims_runtime;
GRANT INSERT ON TABLE ims.audit_events TO ims_runtime;
GRANT USAGE ON SEQUENCE ims.audit_events_event_id_seq TO ims_runtime;

GRANT SELECT ON TABLE
    ims.vendors, ims.warehouses, ims.products, ims.stock_levels,
    ims.orders, ims.order_items, ims.shipments, ims.shipment_items,
    ims.sales_history, ims.low_stock_products, ims.predictive_alerts
TO ims_runtime;

GRANT INSERT ON TABLE
    ims.vendors, ims.warehouses, ims.stock_levels,
    ims.orders, ims.order_items, ims.shipments, ims.shipment_items,
    ims.forecasting_data, ims.stock_movements
TO ims_runtime;

GRANT INSERT ON TABLE ims.predictive_alerts TO ims_runtime;
GRANT INSERT (name, category, description, unit_price, vendor_id, sku,
              unit_of_measure, reorder_point, is_perishable, expiry_days)
    ON TABLE ims.products TO ims_runtime;
GRANT UPDATE (name, category, description, unit_price, vendor_id, sku,
              unit_of_measure, reorder_point, is_perishable, expiry_days, updated_at)
    ON TABLE ims.products TO ims_runtime;
GRANT UPDATE (status, version, acknowledged_by, acknowledged_at,
              resolved_by, resolved_at, updated_at)
    ON TABLE ims.predictive_alerts TO ims_runtime;

GRANT UPDATE ON TABLE
    ims.vendors, ims.warehouses, ims.stock_levels
TO ims_runtime;

GRANT DELETE ON TABLE ims.vendors TO ims_runtime;

GRANT USAGE ON SEQUENCE
    ims.vendors_vendor_id_seq, ims.warehouses_warehouse_id_seq,
    ims.products_product_id_seq, ims.stock_levels_stock_id_seq,
    ims.orders_order_id_seq, ims.order_items_item_id_seq,
    ims.shipments_shipment_id_seq, ims.shipment_items_item_id_seq,
    ims.forecasting_data_forecast_id_seq, ims.stock_movements_movement_id_seq,
    ims.predictive_alerts_alert_id_seq
TO ims_runtime;

-- No function EXECUTE grants: ims currently contains no functions.
-- No privileges are added for anon, authenticated, or service_role.

-- Alembic created this InventoryMS metadata table in exposed public. Supabase
-- default grants gave API roles full access. On ordinary PostgreSQL these roles
-- may not exist. Keep migration admin access intact in either installation.
DO $$
DECLARE api_role text;
BEGIN
    FOR api_role IN SELECT rolname FROM pg_roles
        WHERE rolname IN ('anon', 'authenticated', 'service_role')
    LOOP
        EXECUTE format('REVOKE ALL ON TABLE public.alembic_version FROM %I', api_role);
    END LOOP;
END $$;
ALTER TABLE public.alembic_version ENABLE ROW LEVEL SECURITY;
