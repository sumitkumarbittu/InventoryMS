# Phase 10: Research and policy simulation

Prerequisite: authorized G09, independently revalidated.

## Implementation scope
Isolated fixed vs forecast-assisted policy simulation, same demand and initial state, time-consistent forecasts, common supply scenarios, fill rate/stockouts/inventory/cost, research lab and export.

## Mandatory acceptance criteria
- Deterministic replay, no live mutations, identical scenarios, causal forecast use, metric fixture checks, observed vs assumed data labelled, tables/charts reconcile, negative results retained.
- UI-06: research lab and simulation views integrate with the approved G04 visual system in both themes and responsive layouts.

## Evidence
- `engineering/evidence/phase-10/simulation-manifest.json` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-10/policy-results.csv` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-10/research-limitations.md` (real observations and linked source/test references; committed before verification)

## Test contract
Create substantive tests in `tests/gates/phase10/`. The gate runner executes these with pytest and rejects zero tests, failures, errors and skips. Implement `frontend` package script `test:gate:10` to run the relevant Vitest and/or Playwright suite and emit combined nonempty JUnit XML at `$IMS_JUNIT_PATH`. Do not substitute unit tests for required browser workflows.

Use common random seeds for stochastic scenarios and document lost sales/backorders policy.

## Exit
Use `preflight`, implement only this phase, commit code and substantive evidence, run `verify`, receive automated authorization or verified signed human acceptance as required. If any test or acceptance criterion is unverified, stop. Never fabricate a human attestation. See `engineering/gates/G10.json` and the global policies.
