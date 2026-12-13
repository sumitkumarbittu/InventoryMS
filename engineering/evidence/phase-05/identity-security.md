# Phase 05 individual identity and security verification

On 2026-12-05 the owner authorized replacing shared production bearer credentials. [ADR-006](../../decisions/ADR-006.md) records the design, migration, trust boundaries and rollback. `IDENTITY-01`'s role-aware UI part already worked; this revision adds person-specific credentials and audit attribution.

## Observed local checks

- `IMS_TEST_DATABASE_URL=<disposable local PostgreSQL> .venv/bin/python -m pytest -q tests/gates/phase02 tests/gates/phase03 tests/gates/phase04 tests/gates/phase05`: 35 passed, one upstream Starlette deprecation warning. The isolated database fixtures migrated to revision `0004_user_identity` and were removed after each test.
- `npm --prefix frontend run test:gate:04`: 7 Chromium tests passed after an initial selector ambiguity in the new session test was corrected. These test login, reader and writer UI behavior, session expiry, protected-route 401, logout, mobile navigation and dark theme.
- `IMS_TEST_DATABASE_URL=<disposable local PostgreSQL> .venv/bin/python scripts/validation/phase05_browser.py`: 1 Chromium operational journey passed in 8.8 seconds. The runner issued separate random reader and writer credentials into its isolated database, ran the real FastAPI and Vite processes, and confirmed persisted audit entries identify only `browser-writer`. It removed the database afterwards.
- `tests/gates/phase05/test_identity.py` exercises successful user-specific login, missing/invalid/expired/revoked/disabled tokens, reader write denial, writer audit attribution for two people, logout revocation, administrator issuance/rotation/disable, mode-0600 credential file and role-change rejection. `tests/gates/phase02/test_runtime_permissions.py` verifies actual login grants and denied account creation, role escalation, audit reads and DDL. The delta grant rollback and reapplication passed locally.

No test record was inserted into InventoryMS Sandbox. The live sandbox has zero users and tokens; an administrator must provision real named users before use. Test-only shared tokens are forbidden by production settings. The CLI writes plaintext credentials only to an exclusive file outside Git and never to an API response. Browser test secrets remained in isolated process memory and ignored test traces.

The current visual shell capture uses the isolated synthetic demo database and appears in the [G04 identity review](../phase-04/identity-review/README.md), with eight populated desktop/laptop/tablet/mobile screenshots across both themes. The temporary review token was revoked after capture.

## Actual sandbox state

The InventoryMS Supabase sandbox reported revision `0003_order_counterparties` and zero rows in products, vendors, orders, shipments, stock levels and sales history before the migration. The additive revision `0004_user_identity` applied successfully with transactional DDL. The separate `identity_permissions_upgrade.sql` grant delta applied to the existing `ims_runtime` role. A direct TLS login as `ims_runtime` confirmed SELECT on `app_users` and `access_tokens`, column UPDATE only on `access_tokens.revoked_at`, INSERT on `audit_events`, and denied user INSERT, token-hash UPDATE and audit SELECT. A write probe to `audit_events` was rolled back. An attempted user-role UPDATE failed with insufficient privilege. Read-only administrator checks reported revision `0004_user_identity`, zero rows in all three new identity tables, and no `ims` schema USAGE for `anon`, `authenticated` or `service_role`.

The Supabase security-advisor CLI did not complete: it attempted a local database connection and returned `LegacyDbConnectError`. No advisor PASS is claimed. The direct effective-permission checks above succeeded; remote advisor status remains unverified.

The updated [`verify_runtime_permissions.py`](../../../scripts/security/verify_runtime_permissions.py) then completed against the actual cloud `ims_runtime` login with exit 0: the full table and sequence matrix, token-revocation column boundary, rolled-back authorized writes, forbidden account/role/token-hash changes, audit read denial and Supabase API-role isolation all passed. This independent script result supersedes the earlier ad hoc permission subset, but it does not constitute a Supabase advisor result.

## Limits and gate implications

The migration adds tables and does not rewrite inventory rows. It has no automatic downgrade. The reviewed emergency path revokes the four new grants and redeploys the previous FastAPI version while preserving identity and audit records. A separate database backup and restore are required before any later destructive schema rollback. Individual account provisioning for real people remains an administrator task. Current source and permission changes materially alter the signed G02 scope, and frontend changes materially alter the signed G04 visual scope. G05 final visual acceptance remains a distinct signed decision. Older attestations are retained without modification.
