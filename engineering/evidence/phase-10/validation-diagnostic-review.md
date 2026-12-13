# Validation-only diagnosis of high M5 WAPE

The locked G10 policy benchmark remains unchanged: `simulation-manifest.json`, `policy-results.csv`, `policy-daily.csv` and `policy-comparison.svg` retain their original hashes. This supplementary analysis investigates the already reported **92.938% held-out test WAPE** without evaluating, choosing or tuning against held-out test observations. It uses only M5 observations available through each of the three G07 validation origins (2014-11-15, 2015-03-15 and 2015-07-01) and the 2,016 validation targets from the recorded G07 forecasts. The diagnostic code filters out every test row before computation; `validation-diagnostics.json` records zero test rows used and hashes its inputs and output.

## Validation benchmark comparison

All methods share the same 24 item/store series, three origins, 28-day horizons and 1,751 observed validation units. Naive repeats the last observed day. Seasonal-naive repeats the final seven pre-origin daily observations. Seasonal-average is the previously recorded G07 weekday mean baseline. The selected XGBoost forecast is unchanged.

| Validation method | MAE, units/day | WAPE | Bias, predicted minus actual | Zero-target days |
| --- | ---: | ---: | ---: | ---: |
| Selected XGBoost | 0.719 | 82.727% | +0.010 | 62.897% |
| Naive | 0.844 | 97.144% | -0.063 | 62.897% |
| Seasonal-naive | 0.880 | 101.371% | +0.034 | 62.897% |
| Seasonal-average | 0.770 | 88.692% | -0.005 | 62.897% |

The selected model beat all three simple benchmarks on pooled validation MAE and WAPE. Its pooled validation bias was close to zero, but group biases differ. WAPE is the sum of absolute errors divided by observed units. Sparse positive demand leaves a small denominator relative to the many daily prediction errors. Zero-target days still add to the WAPE numerator whenever a model predicts a positive amount. This explains why WAPE can remain high even when MAE is below one unit; it does **not** prove that every test-period error has the same cause.

## Origin-time demand patterns and negative findings

Groups use only the preceding 365 observed days at each validation origin. ADI of at least 1.32 means sparse arrivals; squared coefficient of variation of positive values of at least 0.49 means variable sizes. A series may change group between origins. There are 72 origin/series pairs: 9 smooth, 49 intermittent, 4 erratic, 6 lumpy and 4 with no positive historical demand.

| Pattern | Pairs | Observed validation units | Zero-target share | Selected model WAPE | Naive WAPE | Seasonal-naive WAPE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Smooth | 9 | 763 | 11.111% | 51.843% | 65.400% | 68.545% |
| Intermittent | 49 | 628 | 71.356% | 113.735% | 141.720% | 133.121% |
| Erratic | 4 | 263 | 28.571% | 83.854% | **81.749%** | 113.688% |
| Lumpy | 6 | 93 | 71.429% | 118.539% | **100.000%** | 121.505% |
| No positive pre-origin demand | 4 | 4 | 97.321% | 198.786% | **100.000%** | **100.000%** |

The selected model loses to naive on erratic, lumpy and previously zero-demand groups. In the last group, just four observed validation units across 112 item-days make WAPE highly unstable. The model's validation bias is +0.369 units/day in the erratic group and -0.100 in the smooth group, so the near-zero pooled bias hides offsetting errors. These are descriptive group findings, with small group counts, not a basis for test-period retuning. No forecast or policy parameters changed.

## Reproduction and limits

Run `python -m scripts.research.validation_diagnostics` in the repository virtualenv. It writes the immutable input hashes, group assignments and pooled measures to `validation-diagnostics.json` and `validation-by-pattern.csv`. The new tests reject any held-out row supplied to the analyzer, verify denominator behavior, rerun byte-for-byte, and confirm the four protected policy-benchmark hashes do not change. The analysis uses recorded M5 sales as observed demand; the separate G10 inventory-policy replay still uses synthetic stock and lead times. The selected model has no claim of calibrated uncertainty or generalization to other retailers.
