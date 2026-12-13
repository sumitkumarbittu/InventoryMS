# Phase 05: Operational frontend

Prerequisite: authorized G04, independently revalidated.

## Implementation scope
Real dashboard and CRUD workspaces for products, stock, warehouses, vendors, orders and shipments; detail pages, filters, pagination, bulk actions, mutation feedback and persisted state.

## Mandatory acceptance criteria
- Each legacy feature has route/API/test mapping.
- CRUD persists across reload.
- failure/empty/access-denied states.
- every active control functional.
- role checks.
- browser journeys pass.
- UI-03: pagination, sorting and filtering are server-backed and remain correct across reloads and data changes.
- UI-04: mobile record tables expose key fields and row actions accessibly without relying on hidden off-screen controls.
- OPS-07: sales orders identify the correct counterparty and do not label customers as suppliers.
- SEC-02: production credentials identify individual users, enforce current roles and expiry/revocation, and attribute writes atomically.

## Evidence
- `engineering/evidence/phase-05/operational-ui-coverage.csv` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-05/browser-review.md` (real observations and linked source/test references; committed before verification)

## Test contract
Create substantive tests in `tests/gates/phase05/`. The gate runner executes these with pytest and rejects zero tests, failures, errors and skips. Implement `frontend` package script `test:gate:05` to run the relevant Vitest and/or Playwright suite and emit combined nonempty JUnit XML at `$IMS_JUNIT_PATH`. Do not substitute unit tests for required browser workflows.

Require actual backend + disposable DB for release-critical E2E.

## Exit
Use `preflight`, implement only this phase, commit code and substantive evidence, run `verify`, receive automated authorization or verified signed human acceptance as required. If any test or acceptance criterion is unverified, stop. Never fabricate a human attestation. See `engineering/gates/G05.json` and the global policies.
