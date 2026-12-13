# Phase 04: React foundation and design system

Prerequisite: authorized G03, independently revalidated.

## Implementation scope
React/TypeScript/Vite, router, TanStack Query, generated API types, tokens, accessible primitives, themes, shell, navigation, responsive forms/tables/charts, error/loading states.

## Mandatory acceptance criteria
- Strict TypeScript, lint, build.
- visual approval on desktop/tablet/mobile.
- keyboard focus and accessibility.
- routes and auth shell function.
- design system documented.

## Evidence
- `engineering/evidence/phase-04/design-system.md` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-04/visual-review.md` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-04/accessibility.md` (real observations and linked source/test references; committed before verification)

## Test contract
Create substantive tests in `tests/gates/phase04/`. The gate runner executes these with pytest and rejects zero tests, failures, errors and skips. Implement `frontend` package script `test:gate:04` to run the relevant Vitest and/or Playwright suite and emit combined nonempty JUnit XML at `$IMS_JUNIT_PATH`. Do not substitute unit tests for required browser workflows.

No fake data in production; use explicitly labelled isolated fixtures.

## Exit
Use `preflight`, implement only this phase, commit code and substantive evidence, run `verify`, receive automated authorization or verified signed human acceptance as required. If any test or acceptance criterion is unverified, stop. Never fabricate a human attestation. See `engineering/gates/G04.json` and the global policies.
