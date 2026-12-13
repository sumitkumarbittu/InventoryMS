# G02 valuation migration and permission review

Date: 2026-12-06. Owner decision: use INR only for new synthetic demonstration records; preserve unknown and imported research currencies. The original G02 signed attestation remains unmodified. Its scope does not cover the following material product permission change, so a new owner signature is required.

## Prechange inspection

InventoryMS Sandbox project `abzyawwkisoypuwmdauj` reported Alembic revision `0005_predictive_alerts`, 12,261,043 logical database bytes, zero products and zero sales rows, no `unit_cost` column, `ims_runtime` schema usage, and no `ims` schema usage for `anon`. The prior runtime grant was table-wide `INSERT` and `UPDATE` on `ims.products`; adding cost columns would have made them writable without an application workflow. The local disposable PostgreSQL test reproduced this grant shape.

## Applied additive SQL

`backend/migrations/versions/0006_valuation_currency.py` adds nullable `products.unit_cost`, `products.cost_currency`, and `sales_history.sale_currency`, plus nonnegative cost and uppercase three-letter currency checks. It does not backfill legacy rows or assign INR to existing data. `backend/migrations/versions/0007_product_write_columns.py` revokes table-wide product `INSERT` and `UPDATE` from `ims_runtime` and grants only columns used by the current product API. It leaves Supabase-managed roles, unrelated schemas, and role memberships untouched. Fresh local role provisioning in `backend/db/runtime_permissions.sql` has the same column-level permissions.

The first cloud 0006 submission failed because its revision guard checked `FOUND` outside the SQL update's PL/pgSQL block. The transaction rolled back: a read-only query confirmed revision 0005, no cost column, and zero product rows. The corrected transaction applied 0006. Revision 0007 then applied successfully. Postchange read-only inspection found revision `0007_product_write_columns`, 12,269,235 logical bytes, zero product, sale, and alert rows. Effective privilege functions returned product `SELECT=true`, table-wide `INSERT=false`, table-wide `UPDATE=false`, `name INSERT/UPDATE=true`, `unit_cost INSERT/UPDATE=false`, `cost_currency INSERT/UPDATE=false`. `anon`, `authenticated`, and `service_role` still lacked `ims` schema usage. No research dataset was uploaded.

## Verification and recovery

On disposable local PostgreSQL, `tests/gates/phase02/test_runtime_permissions.py` connects with an actual `ims_runtime` login, inserts and edits an allowed product name, rejects cost insertion and update, and checks prohibited role/schema operations. `tests/gates/phase12/test_operational_insights.py` tests known INR cost valuation, a separate USD revenue proxy, unknown currency exclusion, mixed currency exclusion and configurable threshold validation. The focused G02/G12 suite passed 12 tests on 2026-12-06. The cloud postchange check used effective privilege functions; it did not perform a fresh cloud runtime-login operation. The earlier G02 cloud runtime-login verification predates this migration and must not be presented as a new login test.

No row data existed in the altered cloud tables at the precheck. If the 0007 permission change must be reversed before use, a migration administrator can revoke the column-level product grants and restore the previous table-level `INSERT, UPDATE` grant after a reviewed security decision. This would reopen the least-privilege exposure and must not happen automatically. If 0006 schema must be reversed after any values are recorded, first take and test a restorable database backup; dropping columns would destroy metadata. Alembic downgrade intentionally refuses both changes. Preserve the existing cloud database and all legacy artifacts.
