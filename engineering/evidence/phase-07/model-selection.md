# Phase 07 model selection and limits

M5 evaluation sales supply 24 unrelated item/store series, not operational InventoryMS stock history. The Phase 06 source-specific Parquet checksum, experiment code checksum, seed, software versions, fold origins and artifact hashes appear in `experiment-manifest.json`. The full actual/predicted 28-day observations appear in `forecast-results.csv`. Research outputs and the reloadable model stay local under ignored `datasets/processed/phase07/`; no research rows enter Supabase.

## Method

Each method receives the same 24 series and three 28-day validation origins. Training at an origin uses only preceding observations; machine learning fits the trailing 365 days per series. Multi-step predictions recursively use earlier predictions as lag inputs, never actual values from the future horizon. Validation pooled MAE alone selects the winner. Three later test origins remain unused until that selection. A source-level 70/15/15 chronological partition from Phase 06 bounds the periods. The final model refits through the validation end and reloads from a local artifact.

Validation MAE, units per item-day: naive 0.844, moving average 0.742, exponential smoothing 0.730, trend 0.771, weekly seasonal 0.770, existing-style ensemble 0.722, ARIMA(1,0,0) 0.796, random forest 0.737, histogram gradient boosting 0.754, XGBoost 0.719. XGBoost wins by 0.003 over the ensemble. This small difference does not establish general superiority.

Held-out XGBoost test: 2,016 item-day predictions; MAE 0.792, RMSE 1.334, signed bias -0.084, WAPE 92.94% on 1,718 observed units, MAPE 62.01% on 747 nonzero actuals, and MASE 0.991 with a 0.799 per-series seasonal-naive scale. These sparse-series percentage errors are unstable around zero. The per-row forecasts are nonnegative.

The interval is a symmetric absolute-error band with radius 1.873 from the validation residual 90th percentile. It achieved 87.70% descriptive test coverage. It is not a calibrated probabilistic forecast, and the interval does not account for heterogeneous series variance. A zero-safe metric yields `null` when its denominator is zero. The CSV contains point forecasts; interval radius and coverage are in the manifest.

## ARIMA evaluation

ARIMA(1,0,0) was fitted independently for each item and validation origin using its preceding 365 observations. It received the same 24 series, three origins, and 28-day horizon as every other candidate. Its pooled validation MAE was 0.796, so validation selection did not choose it. No ARIMA test forecasts were generated after the winner was fixed. The implementation records any nonfinite forecast as an error rather than silently substituting another method.

## Reproduction and operational boundary

After Phase 06 generation, run `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 LOKY_MAX_CPU_COUNT=2 .venv/bin/python -m scripts.ml.phase07`, then `.venv/bin/python -m pytest tests/gates/phase07`. Two consecutive runs produced identical SHA-256 hashes: forecast CSV `e48d08c50993f6ac2b35a9d8ed76ae60ba59c0026e6119dbbf27a4d82e382f03` and selected-model artifact `ed9e6281883aa63ac44fb0df3c4552f4e7a27c7bb1e2678a41621d1a61fb8f92`. The existing production-facing FastAPI monthly statistical forecast route remains separate from this offline research model. Phase 09 must integrate the reviewed registry, permissions and honest fallback before presenting research forecasts as operational decisions. No autonomous ordering occurs.

`scripts/ml/registry.py` loads the selected local model only after checking its artifact hash against the committed manifest. Its outcome monitor reports count, MAE, bias and denominator-safe WAPE; it requests review when observed MAE exceeds 1.5 times validation MAE. The monitor does not retrain, deploy or write operational records. Future Phase 09 integration must supply actual post-deployment outcomes and define its escalation workflow.

The same daily unit forecasts can be summed into calendar-aligned weekly or monthly totals. Aggregation preserves total predicted units and remains tied to the original M5 series; it does not create an operational warehouse identity.
