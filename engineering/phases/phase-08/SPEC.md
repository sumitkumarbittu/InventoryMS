# Phase 08: Inventory decision intelligence

Prerequisite: authorized G07, independently revalidated.

## Implementation scope
Lead-time demand, safety stock, dynamic reorder point and quantity, incoming dates, backorders/reservations, supplier reliability, ABC, demand patterns, risk alerts and explanations.

## Mandatory acceptance criteria
- Independent arithmetic fixtures.
- edge cases and stale/missing forecast.
- nonnegative quantities.
- no double-counting.
- score not called probability without calibration.
- no automatic order execution.
- transactional alert lifecycle.

## Evidence
- `engineering/evidence/phase-08/decision-formulas.md` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-08/decision-fixtures.md` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-08/risk-policy.md` (real observations and linked source/test references; committed before verification)

## Test contract
Create substantive tests in `tests/gates/phase08/`. The gate runner executes these with pytest and rejects zero tests, failures, errors and skips. 
Specify inventory position and service-level assumptions, avoid double counting reservations.

## Exit
Use `preflight`, implement only this phase, commit code and substantive evidence, run `verify`, receive automated authorization or verified signed human acceptance as required. If any test or acceptance criterion is unverified, stop. Never fabricate a human attestation. See `engineering/gates/G08.json` and the global policies.
