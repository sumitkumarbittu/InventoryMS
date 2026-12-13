# G02 runtime permission review and plan

## Pre-change inspection, 2026-12-04

Read-only catalog checks in InventoryMS Sandbox (`abzyawwkisoypuwmdauj`) found no `ims_runtime` role, no role memberships involving that name or the three Supabase API roles, and no functions in `ims`. `postgres` owns the `ims` schema, 11 tables, two views and 11 identity sequences. The `ims` schema ACL is `{postgres=UC/postgres}`; object ACLs are null, so only ownership/default privileges apply. The `public` schema grants `USAGE` but not `CREATE` to `PUBLIC`; the database grants `CONNECT` and `TEMP` but not `CREATE` to `PUBLIC`. Current read-only checks show `anon`, `authenticated`, and `service_role` lack `USAGE` on `ims`. A Supabase security advisor identified a critical defect in our `public.alembic_version` migration metadata table: each API role has full table privileges and row-level security is disabled. This is an InventoryMS-owned object, not a Supabase-managed table.

## Proposed change and impact

[`runtime_permissions.sql`](../../../backend/db/runtime_permissions.sql) creates one passwordless `LOGIN` role with `NOINHERIT`, `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOREPLICATION`, and `NOBYPASSRLS`, then grants only the following privileges. A separate server-side provisioning step sets a random password; the ignored credential file has mode 0600. Alembic continues to use `IMS_DATABASE_URL` as a migration administrator. Production FastAPI requires `IMS_RUNTIME_DATABASE_URL` and checks that its username is `ims_runtime`. No frontend setting receives a database secret.

| Object | Runtime privileges | Implemented need |
| --- | --- | --- |
| `ims` schema | `USAGE` | Resolve private objects |
| vendors | `SELECT, INSERT, UPDATE, DELETE` | Vendor CRUD |
| warehouses, products, stock_levels | `SELECT, INSERT, UPDATE` | Catalog, stock and shipment workflows |
| orders, order_items, shipments, shipment_items | `SELECT, INSERT` | Order and shipment creation and reads |
| sales_history | `SELECT` | Analytics and forecasting input |
| forecasting_data, stock_movements | `INSERT` | Forecast output and stock audit writes |
| low_stock_products view | `SELECT` | Low-stock analytics; underlying table reads also granted |
| warehouse_utilization view | none | No implemented route uses it |
| Ten identity sequences for inserted tables | `USAGE` | Generated IDs on insert |
| sales_history identity sequence | none | No implemented FastAPI insert |
| Functions | none | No `ims` functions exist |
| Other schemas, roles and Supabase API roles | none added | Outside runtime scope |
| `public.alembic_version` | revoke API-role grants; enable RLS | Protect InventoryMS migration metadata from Data API writes |

This grants the FastAPI process the aggregate permissions of its implemented reader and writer routes. HTTP authorization still separates readers and writers. The runtime role cannot create or own schema objects, run Alembic, manage roles, or access `ims` through Supabase Data API roles. Existing table data is unchanged. The default PostgreSQL `PUBLIC` database `CONNECT` and `TEMP` privileges remain unchanged, as removing them would affect unrelated roles.

## Rollback and validation plan

[`runtime_permissions_rollback.sql`](../../../backend/db/runtime_permissions_rollback.sql) first disables login, then revokes exactly the runtime grants above. It preserves the role for audit and does not touch existing data, other roles or Supabase-managed schemas. Restore the previous server deployment configuration if the FastAPI runtime cannot connect. The `public.alembic_version` protection remains in place on runtime rollback because restoring its prior API-role full grants would reopen the documented critical defect. If that hardening unexpectedly blocks a migration, use the separate migration administrator to repair its owner privileges; any return to the exposed grants requires a new security review. Do not revoke `PUBLIC` privileges or alter Supabase-managed roles. Before cloud application, the same grant SQL and rollback were tested in a disposable local PostgreSQL 17 database. Actual login tests covered permitted reads and inserts, and denied audit reads, order deletion, DDL, role creation and role escalation. Cloud validation must repeat effective checks through the new login, verify API-role isolation, and rerun the security advisor.

## Applied sandbox result, 2026-12-04

The reviewed SQL applied successfully to InventoryMS Sandbox as the `ims_runtime_least_privilege` migration. [`provision_runtime.py`](../../../scripts/security/provision_runtime.py) generated a random password into ignored `backend/runtime.env` with mode 0600 and verified a direct TLS login as `ims_runtime`. No password, admin DSN, or runtime DSN entered Git, the frontend, an API response, or the redacted evidence. FastAPI production settings now require that runtime DSN; Alembic still uses the separate admin DSN.

[`verify_runtime_permissions.py`](../../../scripts/security/verify_runtime_permissions.py) connected as the actual cloud runtime role and passed the complete table and sequence matrix, role-attribute and membership checks, allowed product and view reads, rolled-back vendor insert/update/delete, and denied audit read, order deletion, schema DDL, role creation and `SET ROLE postgres`. It also checked that the three API roles cannot use `ims` or read/write `public.alembic_version`, and that RLS is enabled on the latter. A separate read-only catalog query found no runtime `USAGE` on `auth` or `storage`, no `SELECT` on `auth.users` or `storage.objects`, and no `CREATE` on `public`. The Supabase security advisor then reported zero warning-or-higher security issues with its security check complete. These checks do not prove that future application routes or new objects will need no additional grants; such changes require new permission review.

## Phase 05 schema delta under review, 2026-12-04

Revision `0003_order_counterparties` changes only columns and a check constraint on the existing `ims.orders` table. It adds no schema, table, sequence, function, role, membership, or grant. Existing table-level `SELECT, INSERT` rights for `ims_runtime` continue to cover the table; API roles receive no direct `ims` grants. The retained local permission suite passed after the revision. The migration and its two new fields have **not** been applied to InventoryMS Sandbox, and no new cloud effective-permission check is claimed. Because the signed G02 decision scope includes migrations, the prior G02 signature cannot authorize this changed scope; fresh owner review and a signature are required before G03–G05 progression.

## Identity permission delta, 2026-12-05

The Phase 05 security change in [ADR-006](../../decisions/ADR-006.md) adds `ims.app_users`, `ims.access_tokens` and `ims.audit_events` through revision `0004_user_identity`. The existing sandbox was at revision 0003 with zero rows in six checked operational tables; revision 0004 then applied. `identity_permissions_upgrade.sql` granted `ims_runtime` SELECT on the two identity lookup tables, UPDATE only on `access_tokens.revoked_at`, INSERT on `audit_events` and USAGE on its identity sequence. No other role or schema received a grant. Direct TLS login as `ims_runtime` verified these effective rights and denied user INSERT, token-hash UPDATE, audit SELECT and role UPDATE. The audit write probe rolled back. `anon`, `authenticated` and `service_role` still lack `ims` schema USAGE. The three new tables each contain zero rows. The retained local permission suite also tested the delta rollback and reapplication. The remote Supabase advisor check did not complete because the CLI attempted a local database connection; no advisor success is claimed. See [identity-security.md](../phase-05/identity-security.md) for exact observations and limitations.
