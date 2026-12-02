# Phase 09: Predictive frontend integration

Prerequisite: approved G08, independently revalidated.

## Implementation scope
Forecast workspace, stock projections, supplier intelligence, risk/replenishment centres, classification, monitoring, notifications, data centre, export, real job states.

## Mandatory acceptance criteria
- UI/API fixture comparisons, filters and drill-downs, uncertainty and missing data states, real job progress or status, accessibility, all active controls work, screenshots approved.

## Evidence
- `engineering/evidence/phase-09/predictive-ui-coverage.csv` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-09/predictive-visual-review.md` (real observations and linked source/test references; committed before verification)

## Test contract
Create substantive tests in `tests/gates/phase09/`. The gate runner executes these with pytest and rejects zero tests, failures, errors and skips. Implement `frontend` package script `test:gate:09` to run the relevant Vitest and/or Playwright suite and emit combined nonempty JUnit XML at `$IMS_JUNIT_PATH`. Do not substitute unit tests for required browser workflows.

Forecast and recommendation explanations reflect real factors; do not fake progress.

## Exit
Use `preflight`, implement only this phase, commit code and substantive evidence, run `verify`, obtain human review, then record `approve`. If any test or acceptance criterion is unverified, stop. Do not generate approval yourself. See `engineering/gates/G09.json` and the global policies.
