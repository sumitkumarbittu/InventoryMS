REVOKE ALL ON ims.password_credentials, ims.app_sessions FROM ims_runtime;
REVOKE UPDATE (failed_attempts, retry_after) ON ims.password_credentials FROM ims_runtime;
REVOKE UPDATE (revoked_at) ON ims.app_sessions FROM ims_runtime;
-- Emergency rollback. Run as migration administrator; preserve the role for audit.
ALTER ROLE ims_runtime NOLOGIN;
REVOKE USAGE ON SCHEMA ims FROM ims_runtime;
REVOKE SELECT, INSERT ON TABLE ims.predictive_alerts FROM ims_runtime;
REVOKE UPDATE (status, version, acknowledged_by, acknowledged_at,
               resolved_by, resolved_at, updated_at)
    ON TABLE ims.predictive_alerts FROM ims_runtime;
REVOKE USAGE ON SEQUENCE ims.predictive_alerts_alert_id_seq FROM ims_runtime;
REVOKE SELECT ON TABLE ims.app_users, ims.access_tokens FROM ims_runtime;
REVOKE UPDATE (revoked_at) ON TABLE ims.access_tokens FROM ims_runtime;
REVOKE INSERT ON TABLE ims.audit_events FROM ims_runtime;
REVOKE USAGE ON SEQUENCE ims.audit_events_event_id_seq FROM ims_runtime;
REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE
    ims.vendors, ims.warehouses, ims.products, ims.stock_levels,
    ims.orders, ims.order_items, ims.shipments, ims.shipment_items
FROM ims_runtime;
REVOKE SELECT ON TABLE ims.sales_history, ims.low_stock_products FROM ims_runtime;
REVOKE INSERT ON TABLE ims.forecasting_data, ims.stock_movements FROM ims_runtime;
REVOKE USAGE ON SEQUENCE
    ims.vendors_vendor_id_seq, ims.warehouses_warehouse_id_seq,
    ims.products_product_id_seq, ims.stock_levels_stock_id_seq,
    ims.orders_order_id_seq, ims.order_items_item_id_seq,
    ims.shipments_shipment_id_seq, ims.shipment_items_item_id_seq,
    ims.forecasting_data_forecast_id_seq, ims.stock_movements_movement_id_seq
FROM ims_runtime;
