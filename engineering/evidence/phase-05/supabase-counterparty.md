# Revision 0003 Supabase Sandbox verification

Date: 2026-12-04. Target: InventoryMS Sandbox, project `abzyawwkisoypuwmdauj` in `ap-south-1`. This is the existing development/integration project, not a production release. No research data or demonstration fixture was uploaded.

## Before migration

The project reported `ACTIVE_HEALTHY`, PostgreSQL `17.12.0.002`, and Alembic revision `0002_private_schema_indexes`. `ims.orders` and `ims.vendors` each contained zero rows. `ims.orders` lacked `customer_name` and `counterparty_status`, and `vendor_id` was NOT NULL. Effective privilege queries returned `ims_runtime` SELECT=true, INSERT=true, UPDATE=false on `ims.orders`; `anon`, `authenticated`, and `service_role` SELECT=false. The Supabase security check completed with zero warning-or-higher issues.

## Applied migration

The Supabase `apply_migration` tool applied `ims_order_counterparties_0003` successfully as migration version `20261204163738`. Its single PostgreSQL `DO` statement required Alembic revision 0002 and absent target columns, then performed the same column, legacy-label, nullability and check-constraint changes as Alembic revision `0003_order_counterparties`. It updated the InventoryMS-owned `public.alembic_version` row to 0003. It did not grant privileges, alter Supabase-managed schemas or roles, or upload records. The local revision-0003 migration and populated legacy-row upgrade had already passed against disposable PostgreSQL, and a separate local custom-format backup restored a legacy and a new sale into a distinct database. See [the restore drill](../phase-02/restore-drill.md) and [ADR-007](../../decisions/ADR-007.md).

## After migration

Read-only cloud queries confirmed Alembic revision `0003_order_counterparties`, both new columns, nullable `vendor_id`, and a validated `ck_orders_counterparty` constraint. `ims.orders` still contained zero rows. The Supabase migration list included `ims_order_counterparties_0003`. Effective privilege queries still returned runtime SELECT=true, INSERT=true, UPDATE=false, and SELECT=false for all three API roles. The Supabase security check completed with zero warning-or-higher issues.

The server-side `verify_runtime_permissions.py` connected through the actual `ims_runtime` login and passed its full table/sequence matrix, role attributes, allowed operations, denied operations and API-role isolation. A second runtime probe inserted a sale with `customer_name` and no vendor ID, read it, and rolled back. An attempted sale without a customer failed the check constraint. An attempted order UPDATE failed with insufficient privilege. A final count confirmed the probe ID was absent. All probe operations used explicit negative IDs and left no persistent rows or sequence changes.

No Supabase backup or production recovery-time claim follows from this check. No production release has occurred.
