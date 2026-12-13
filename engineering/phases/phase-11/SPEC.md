# Phase 11: AI extensibility framework

Prerequisite: authorized G10, independently revalidated.

## Implementation scope
Provider abstraction, typed action registry, context/permissions, feature flags, budgets/timeouts, audit, approval lifecycle, contextual UI slots. No mandatory provider.

## Mandatory acceptance criteria
- Disabled provider app fully works.
- unauthorized actions denied.
- no arbitrary SQL.
- read tools cannot mutate.
- write approval bound to exact payload and expires.
- replay prevented.
- provider failures handled.
- no data leakage.

## Evidence
- `engineering/evidence/phase-11/ai-action-contracts.md` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-11/ai-threat-model.md` (real observations and linked source/test references; committed before verification)

## Test contract
Create substantive tests in `tests/gates/phase11/`. The gate runner executes these with pytest and rejects zero tests, failures, errors and skips. Implement `frontend` package script `test:gate:11` to run the relevant Vitest and/or Playwright suite and emit combined nonempty JUnit XML at `$IMS_JUNIT_PATH`. Do not substitute unit tests for required browser workflows.

No autonomous purchase, no placeholder live AI output.

## Exit
Use `preflight`, implement only this phase, commit code and substantive evidence, run `verify`, receive automated authorization or verified signed human acceptance as required. If any test or acceptance criterion is unverified, stop. Never fabricate a human attestation. See `engineering/gates/G11.json` and the global policies.
