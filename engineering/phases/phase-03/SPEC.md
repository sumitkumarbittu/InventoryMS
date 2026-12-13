# Phase 03: FastAPI migration and operational parity

Prerequisite: authorized G02, independently revalidated.

## Implementation scope
Port all inventory CRUD, stock movement, orders, shipments, analytics, baseline forecast endpoints; typed schemas, transactions, authentication/RBAC, health/readiness, OpenAPI, structured errors.

## Mandatory acceptance criteria
- Legacy parity matrix resolved.
- negative authorization tests.
- atomic stock/order changes.
- health distinguishes database failure.
- local development startup uses FastAPI only; legacy Flask entry points are disabled and archived.
- generated client contract stable.

## Evidence
- `engineering/evidence/phase-03/api-parity.csv` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-03/openapi.json` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-03/api-security.md` (real observations and linked source/test references; committed before verification)

## Test contract
Create substantive tests in `tests/gates/phase03/`. The gate runner executes these with pytest and rejects zero tests, failures, errors and skips. 
Maintain legacy regression fixtures and enforce server-side permissions.

## Exit
Use `preflight`, implement only this phase, commit code and substantive evidence, run `verify`, receive automated authorization or verified signed human acceptance as required. If any test or acceptance criterion is unverified, stop. Never fabricate a human attestation. See `engineering/gates/G03.json` and the global policies.
