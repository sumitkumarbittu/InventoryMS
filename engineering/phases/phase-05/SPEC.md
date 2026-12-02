# Phase 05: Operational frontend

Prerequisite: approved G04, independently revalidated.

## Implementation scope
Real dashboard and CRUD workspaces for products, stock, warehouses, vendors, orders and shipments; detail pages, filters, pagination, bulk actions, mutation feedback and persisted state.

## Mandatory acceptance criteria
- Each legacy feature has route/API/test mapping.
- CRUD persists across reload.
- failure/empty/access-denied states.
- every active control functional.
- role checks.
- browser journeys pass.

## Evidence
- `engineering/evidence/phase-05/operational-ui-coverage.csv` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-05/browser-review.md` (real observations and linked source/test references; committed before verification)

## Test contract
Create substantive tests in `tests/gates/phase05/`. The gate runner executes these with pytest and rejects zero tests, failures, errors and skips. Implement `frontend` package script `test:gate:05` to run the relevant Vitest and/or Playwright suite and emit combined nonempty JUnit XML at `$IMS_JUNIT_PATH`. Do not substitute unit tests for required browser workflows.

Require actual backend + disposable DB for release-critical E2E.

## Exit
Use `preflight`, implement only this phase, commit code and substantive evidence, run `verify`, obtain human review, then record `approve`. If any test or acceptance criterion is unverified, stop. Do not generate approval yourself. See `engineering/gates/G05.json` and the global policies.
