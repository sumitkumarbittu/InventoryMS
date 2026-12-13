# Phase 00: Repository audit and initialization

Prerequisite: clean canonical checkout with this kit installed.

## Implementation scope
Inventory both repos, commits, routes, templates, schema, dependencies, licenses and data sources; select InventoryMS canonical; preserve immutable baseline tag; attempt legacy startup without leaking secrets; classify legacy bugs.

## Mandatory acceptance criteria
- Baseline commit IDs and source references.
- parity inventory including stock, orders and shipments.
- documented startup attempt and defects.
- verify baseline backup/tag, explicit legacy-data preservation decision, and separate license/academic attribution.
- no destructive changes.

## Evidence
- `engineering/evidence/phase-00/baseline-audit.md` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-00/parity-inventory.csv` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-00/baseline-startup.md` (real observations and linked source/test references; committed before verification)
- LICENSE and ATTRIBUTION.md (owner-confirmed software license and source-credit facts; committed before verification)
- engineering/evidence/phase-00/owner-decisions.md (explicit owner scope and rights decisions; committed before verification)

## Test contract
Create substantive tests in `tests/gates/phase00/`. The gate runner executes these with pytest and rejects zero tests, failures, errors and skips. 
Historical audit checks only; do not require defective Flask runtime to pass after migration.

## Exit
Use `preflight`, implement only this phase, commit code and substantive evidence, run `verify`, receive automated authorization or verified signed human acceptance as required. If any test or acceptance criterion is unverified, stop. Never fabricate a human attestation. See `engineering/gates/G00.json` and the global policies.
