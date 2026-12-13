-- Apply as migration administrator after revision 0004 on an existing ims_runtime installation.
-- Additive grants only. No Supabase-managed role or schema is changed.
GRANT SELECT ON TABLE ims.app_users, ims.access_tokens TO ims_runtime;
GRANT UPDATE (revoked_at) ON TABLE ims.access_tokens TO ims_runtime;
GRANT INSERT ON TABLE ims.audit_events TO ims_runtime;
GRANT USAGE ON SEQUENCE ims.audit_events_event_id_seq TO ims_runtime;
