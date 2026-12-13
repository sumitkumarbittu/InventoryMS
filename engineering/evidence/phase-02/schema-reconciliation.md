# Phase 02 schema reconciliation, 2026-12-02

## Scope and source

The legacy source is [`database_schema.sql`](../../../database_schema.sql). It describes ten inventory tables but mixes PostgreSQL and MySQL syntax, so it is a design reference, not an executable PostgreSQL migration. The native schema is [`0001_native_inventory.py`](../../../backend/migrations/versions/0001_native_inventory.py) under the private `ims` schema. It preserves the ten table names and adds `stock_movements` for an audit trail. Identity columns replace `SERIAL` and `AUTO_INCREMENT`; text plus `CHECK` constraints replaces `ENUM`. Generated totals and available stock remain generated. The two legacy views have PostgreSQL equivalents.

The migration intentionally strengthens data rules: nonnegative stock, reservation bounds, warehouse capacity, prices, and quantities. It uses `timestamptz` for timestamps and restricts parent deletion for shipments and orders to avoid losing transaction history. The follow-up [`0002_private_schema_indexes.py`](../../../backend/migrations/versions/0002_private_schema_indexes.py) indexes foreign keys and gives both views invoker privileges. These changes require a source data quality check before any real import. The source repository contains no approved, inspectable production data export.

## Local observations

On a disposable PostgreSQL 17 database, `alembic upgrade head` created 11 base tables and 2 views with no seeded inventory rows. `alembic downgrade base` removed the empty `ims` schema. With synthetic rows present, downgrade failed and preserved the rows. [`test_postgres.py`](../../../tests/gates/phase02/test_postgres.py) checks these behaviors, constraints, foreign-key indexes, view permissions, concurrent updates, and row-count comparison.

The synthetic restore source and target both reported: vendors 1, warehouses 1, products 1, stock_levels 1, stock_movements 0, and Alembic version `0001_native_inventory`. Other baseline tables were empty in the source. The restored target has 11 base tables and 2 views. The read-only [`row_counts`](../../../backend/db/reconcile.py) function enumerates all ten baseline tables and [`count_differences`](../../../backend/db/reconcile.py) identifies any mismatch.

The newly created InventoryMS Supabase sandbox was empty before migration. After upgrading it to `0002_private_schema_indexes`, read-only checks returned 11 base tables, 2 views, and zero rows for every baseline table. This confirms that the cloud schema matches the expected object counts and has no demo data. It is not a source-to-target reconciliation because no real source export was supplied.

## Remaining verification

No real legacy database or approved source export was available. Real source-to-target row counts, primary-key coverage, type conversion, referential integrity, and application-level reconciliation remain unverified. Do not describe this local synthetic reconciliation as a production migration.

## 2026-12-04 authorized fresh-baseline scope

ADR-003 records the owner's explicit decision to proceed from a fresh Supabase PostgreSQL baseline while deferring legacy Render record recovery. The legacy service remains inaccessible and unverified, not empty. The existing pre-migration read-only observation of no ims schema and post-migration observations of 11 base tables, two views and zero baseline table rows support fresh initialization only. The local synthetic backup and separate restore drill remains technical evidence for the restore mechanism, not for legacy recovery. A later import of any recovered legacy records requires its own backup, restore, source counts, key and referential reconciliation and authorization. No migration or cloud write was performed for this scope decision.

## 2026-12-04 revalidation

The Supabase project API reported InventoryMS Sandbox (`abzyawwkisoypuwmdauj`) as `ACTIVE_HEALTHY`. A read-only SQL query against its `postgres` database returned PostgreSQL 17.12, 11 `ims` base tables, two `ims` views, zero `ims.products` rows and zero `ims.stock_levels` rows. This is a current connectivity and spot-check observation, not a complete row-count reconciliation or a claim about inaccessible legacy records. The G02 local integration suite was rerun against a new disposable PostgreSQL 17 container on loopback; all four tests passed, including empty upgrade and downgrade, populated downgrade refusal, constraints, concurrent stock updates, and reconciliation and budget checks. The gate runner retains the complete JUnit and command logs under `.ims-dek/reports/G02/`.
