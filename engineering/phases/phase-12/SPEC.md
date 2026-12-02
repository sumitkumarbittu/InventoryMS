# Phase 12: System-wide verification

Prerequisite: approved G11, independently revalidated.

## Implementation scope
Full regression and security, API/db/load checks, bundle performance, accessibility, resource budgets, recovery, browser coverage, critical defects resolved.

## Mandatory acceptance criteria
- All retained gates rerun.
- no release-blocking defects.
- budget measurements.
- authorization and recovery proven.
- visual approval.
- every requirement traceable.
- performance targets recorded and met.

## Evidence
- `engineering/evidence/phase-12/release-test-report.md` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-12/defect-register.md` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-12/performance-budget.md` (real observations and linked source/test references; committed before verification)

## Test contract
Create substantive tests in `tests/gates/phase12/`. The gate runner executes these with pytest and rejects zero tests, failures, errors and skips. Implement `frontend` package script `test:gate:12` to run the relevant Vitest and/or Playwright suite and emit combined nonempty JUnit XML at `$IMS_JUNIT_PATH`. Do not substitute unit tests for required browser workflows.

Performance targets approved before measurements, not adjusted to fit results.

## Exit
Use `preflight`, implement only this phase, commit code and substantive evidence, run `verify`, obtain human review, then record `approve`. If any test or acceptance criterion is unverified, stop. Do not generate approval yourself. See `engineering/gates/G12.json` and the global policies.
