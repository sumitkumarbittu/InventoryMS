# Phase 01: Engineering foundation

Prerequisite: authorized G00, independently revalidated.

## Implementation scope
Create monorepo skeleton, locked dependencies, FastAPI and React smoke apps, lint/typecheck, environment schema, GitHub CI, dev instructions, test conventions. Configure branch protection externally.

## Mandatory acceptance criteria
- Fresh checkout installation, both builds/smokes, strict TypeScript, backend checks, CI fails on intentionally failing fixture in isolated branch.
- no tracked secrets.
- preserve baseline.

## Evidence
- `engineering/evidence/phase-01/setup.md` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-01/ci-verification.md` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-01/architecture-decisions.md` (real observations and linked source/test references; committed before verification)

## Test contract
Create substantive tests in `tests/gates/phase01/`. The gate runner executes these with pytest and rejects zero tests, failures, errors and skips. 
Define durable root tests/gates/phase01 and frontend scripts lint, typecheck, build.

## Exit
Use `preflight`, implement only this phase, commit code and substantive evidence, run `verify`, receive automated authorization or verified signed human acceptance as required. If any test or acceptance criterion is unverified, stop. Never fabricate a human attestation. See `engineering/gates/G01.json` and the global policies.
