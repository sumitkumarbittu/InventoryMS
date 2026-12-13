# Phase 02: Supabase PostgreSQL migration

Prerequisite: authorized G01, independently revalidated.

## Implementation scope
Native PostgreSQL schema, Alembic, SQLAlchemy/Psycopg; local PostgreSQL test DB; Supabase sandbox credentials via env; transactions, indexes, backup/restore, data reconciliation; size monitoring.

## Mandatory acceptance criteria
- Empty upgrade and rollback policy tested.
- declared fresh baseline schema and zero-row counts reconcile; any later legacy migration needs separate source reconciliation.
- constraints and concurrent stock changes tested.
- backup restored to separate DB.
- actual Supabase connectivity verified.
- budget and least privilege documented.

## Evidence
- `engineering/evidence/phase-02/schema-reconciliation.md` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-02/restore-drill.md` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-02/supabase-budget.md` (real observations and linked source/test references; committed before verification)

## Test contract
Create substantive tests in `tests/gates/phase02/`. The gate runner executes these with pytest and rejects zero tests, failures, errors and skips. 
No destructive remote testing; use disposable local database for destructive tests.

## Exit
Use `preflight`, implement only this phase, commit code and substantive evidence, run `verify`, receive automated authorization or verified signed human acceptance as required. If any test or acceptance criterion is unverified, stop. Never fabricate a human attestation. See `engineering/gates/G02.json` and the global policies.
