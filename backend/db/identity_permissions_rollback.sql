-- Emergency permission rollback. Preserve all user, token, and audit records.
REVOKE SELECT ON TABLE ims.app_users, ims.access_tokens FROM ims_runtime;
REVOKE UPDATE (revoked_at) ON TABLE ims.access_tokens FROM ims_runtime;
REVOKE INSERT ON TABLE ims.audit_events FROM ims_runtime;
REVOKE USAGE ON SEQUENCE ims.audit_events_event_id_seq FROM ims_runtime;
