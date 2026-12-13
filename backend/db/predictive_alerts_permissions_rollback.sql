-- Emergency alert permission rollback; run as migration administrator.
-- Keep alert episodes and audit rows intact for investigation or recovery.
REVOKE SELECT, INSERT ON TABLE ims.predictive_alerts FROM ims_runtime;
REVOKE UPDATE (status, version, acknowledged_by, acknowledged_at,
               resolved_by, resolved_at, updated_at)
    ON TABLE ims.predictive_alerts FROM ims_runtime;
REVOKE USAGE ON SEQUENCE ims.predictive_alerts_alert_id_seq FROM ims_runtime;
