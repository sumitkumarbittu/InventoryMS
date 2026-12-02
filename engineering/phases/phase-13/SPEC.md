# Phase 13: Deployment and academic finalization

Prerequisite: approved G12, independently revalidated.

## Implementation scope
Deploy React/FastAPI independently of Supabase; durable worker/artifacts plan; production env, smoke, runbook, demo, final report, release tag and traceability.

## Mandatory acceptance criteria
- Real deployed URLs and smoke.
- secure connection, no paid service without approval.
- restart/recovery tested.
- jobs honest about interruption.
- final academic report reconciles stack change and experimental evidence.
- release tag.

## Evidence
- `engineering/evidence/phase-13/deployment-runbook.md` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-13/production-smoke.md` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-13/final-traceability.csv` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-13/academic-changes.md` (real observations and linked source/test references; committed before verification)

## Test contract
Create substantive tests in `tests/gates/phase13/`. The gate runner executes these with pytest and rejects zero tests, failures, errors and skips. 
No claim of deployed/complete without actual external verification.

## Exit
Use `preflight`, implement only this phase, commit code and substantive evidence, run `verify`, obtain human review, then record `approve`. If any test or acceptance criterion is unverified, stop. Do not generate approval yourself. See `engineering/gates/G13.json` and the global policies.
