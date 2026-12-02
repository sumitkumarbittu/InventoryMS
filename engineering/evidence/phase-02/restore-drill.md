# Phase 02 local restore drill, 2026-12-02

Disposable PostgreSQL 17 container `ims-phase02-postgres` held synthetic rows in `ims_test`. The drill used PostgreSQL custom format and restored into a distinct database `ims_restore` in the same container:

```sh
docker exec ims-phase02-postgres pg_dump -U postgres -d ims_test -Fc -f /tmp/ims-phase02.dump
docker exec ims-phase02-postgres createdb -U postgres ims_restore
docker exec ims-phase02-postgres pg_restore -U postgres -d ims_restore /tmp/ims-phase02.dump
```

All three commands exited 0. Source and restore both returned `1, 1, 1, 1, 0, 0001_native_inventory` for vendors, warehouses, products, stock_levels, stock_movements, and Alembic version. The restored database reported 11 base tables, 2 views, and 8,672,947 bytes via `pg_database_size`. The dump stayed inside the disposable container. This verifies a local logical restore with synthetic data; it does not verify Supabase backups or a production recovery time.
