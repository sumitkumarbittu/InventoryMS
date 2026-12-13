# Phase 06: Data engineering

Prerequisite: authorized G05, independently revalidated.

## Implementation scope
Dataset provenance/license, CSV/Excel import preview and validation, idempotency, date/time granularity, zero vs missing, stockout censoring, lag and shifted rolling features, EDA, Parquet storage.

## Mandatory acceptance criteria
- Valid/invalid/duplicate import fixtures.
- deterministic data hash.
- future-data mutation test.
- no future-dependent features.
- chronological partitions.
- documented dataset scale and Supabase budget.

## Evidence
- `engineering/evidence/phase-06/dataset-manifest.json` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-06/data-validation.md` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-06/feature-spec.md` (real observations and linked source/test references; committed before verification)

## Test contract
Create substantive tests in `tests/gates/phase06/`. The gate runner executes these with pytest and rejects zero tests, failures, errors and skips. 
Never use full research dataset in cloud DB by default.

## Exit
Use `preflight`, implement only this phase, commit code and substantive evidence, run `verify`, receive automated authorization or verified signed human acceptance as required. If any test or acceptance criterion is unverified, stop. Never fabricate a human attestation. See `engineering/gates/G06.json` and the global policies.
