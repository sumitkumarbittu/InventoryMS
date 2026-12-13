# Phase 07: Forecasting and ML

Prerequisite: authorized G06, independently revalidated.

## Implementation scope
Correct naive and existing statistical baselines; Random Forest and gradient boosting; evaluate XGBoost and ARIMA/SARIMA where justified; rolling origins, model selection on validation only, locked test, uncertainty, model registry, monitoring.

## Mandatory acceptance criteria
- Real training/prediction.
- common folds and horizon.
- held-out leakage tests.
- zero-safe metrics and denominator reporting.
- reproducible artifacts.
- model reload.
- nonnegative predictions.
- test results not used to select model.
- distinguish interval calibration.

## Evidence
- `engineering/evidence/phase-07/experiment-manifest.json` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-07/forecast-results.csv` (real observations and linked source/test references; committed before verification)
- `engineering/evidence/phase-07/model-selection.md` (real observations and linked source/test references; committed before verification)

## Test contract
Create substantive tests in `tests/gates/phase07/`. The gate runner executes these with pytest and rejects zero tests, failures, errors and skips. 
Do not require complex model to win; document conditional exclusions and obtain approval.

## Exit
Use `preflight`, implement only this phase, commit code and substantive evidence, run `verify`, receive automated authorization or verified signed human acceptance as required. If any test or acceptance criterion is unverified, stop. Never fabricate a human attestation. See `engineering/gates/G07.json` and the global policies.
