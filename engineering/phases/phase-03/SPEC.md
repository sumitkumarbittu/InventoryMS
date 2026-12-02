# Phase 03: FastAPI migration and operational parity

Prerequisite: approved G02, independently revalidated.

## Implementation scope
Port all inventory CRUD, stock movement, orders, shipments, analytics, baseline forecast endpoints; typed schemas, transactions, authentication/RBAC, health/readiness, OpenAPI, structured errors.

## Mandatory acceptance criteria
- Legacy parity matrix resolved.
- negative authorization tests.
- atomic stock/order changes.
- health distinguishes database failure.
- no active Flask runtime after cutover.
- generated client contract stable.

## Evidence
- `engineering/evidence/phase-03/api-parity.csv` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-03/openapi.json` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-03/api-security.md` (real observations and linked source/test references; committed before verification)

## Test contract
Create substantive tests in `tests/gates/phase03/`. The gate runner executes these with pytest and rejects zero tests, failures, errors and skips. 
Maintain legacy regression fixtures and enforce server-side permissions.

## Exit
Use `preflight`, implement only this phase, commit code and substantive evidence, run `verify`, obtain human review, then record `approve`. If any test or acceptance criterion is unverified, stop. Do not generate approval yourself. See `engineering/gates/G03.json` and the global policies.
