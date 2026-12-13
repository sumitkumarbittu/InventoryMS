# Phase 02 local restore drill, 2026-12-02

Disposable PostgreSQL 17 container `ims-phase02-postgres` held synthetic rows in `ims_test`. The drill used PostgreSQL custom format and restored into a distinct database `ims_restore` in the same container:

```sh
docker exec ims-phase02-postgres pg_dump -U postgres -d ims_test -Fc -f /tmp/ims-phase02.dump
docker exec ims-phase02-postgres createdb -U postgres ims_restore
docker exec ims-phase02-postgres pg_restore -U postgres -d ims_restore /tmp/ims-phase02.dump
```

All three commands exited 0. Source and restore both returned `1, 1, 1, 1, 0, 0001_native_inventory` for vendors, warehouses, products, stock_levels, stock_movements, and Alembic version. The restored database reported 11 base tables, 2 views, and 8,672,947 bytes via `pg_database_size`. The dump stayed inside the disposable container. This verifies a local logical restore with synthetic data; it does not verify Supabase backups or a production recovery time.

## Revision 0003 restoration rehearsal, 2026-12-04

The same local disposable PostgreSQL service hosted two newly created databases. The source migrated to revision 0002, received one legacy sale, then upgraded to revision 0003 and received one new sale with `customer_name`. `pg_dump -Fc` produced a custom-format backup inside the container. `pg_restore` loaded it into the distinct target database. The target matched the source on both order rows and reported Alembic revision `0003_order_counterparties`. The legacy row retained its original vendor ID and `legacy_unverified` status; the new sale retained a null vendor ID and `Restore customer` as its customer name. The run exited 0 and reported `restore_verified: true`, `rows: 2`, `legacy_rows: 1`, `new_sales: 1`, `separate_database: true`. Both test databases and the temporary dump were removed after comparison.

The first rehearsal attempt failed before backup because the Python database driver rejected a SQLAlchemy URL containing `+psycopg`; the corrected run used a plain PostgreSQL URL and passed. This drill validates local logical restoration for revision 0003. It does not establish a Supabase recovery point or authorize a production restore.
