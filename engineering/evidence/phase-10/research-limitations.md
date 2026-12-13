# Phase 10 historical research and limitations

## Experiment and lineage

`python -m scripts.research.phase10` replays the three held-out G07 M5 origins (2015-09-01, 2016-01-01 and 2016-04-20) over 24 sampled item/store series. Each origin has 28 observed daily sales and an origin-time forecast from the validation-selected XGBoost model. The 72 scenarios run both policies against identical demand, initial stock, supplier lead time, evaluation period, safety units and arrival rules. The experiment uses no randomness; seed 610 is reserved and does not affect the outcome. Source, model-result, code and output hashes appear in `simulation-manifest.json`. Raw acquisition provenance stays in the four dataset manifests and Phase 06 report; no research rows were uploaded to Supabase.

The M5 daily sales are observed. Initial stock and supplier lead times come from Phase 06 deterministic **synthetic** inventory. Fixed threshold estimates daily demand from the preceding 28 observed days. Forecast assistance uses the selected model's held-out origin forecast. Neither policy reads subsequent actual sales to make an order decision. Both use a 14-day target coverage window and two safety units. Orders arrive before demand after the same lead time. Unfilled demand is lost sales and does not become a backorder. Orders whose arrival falls beyond the 28-day evaluation horizon are not placed. There is no autonomous ordering or live inventory mutation.

## Actual held-out results

| Measure | Fixed threshold | Forecast assisted |
| --- | ---: | ---: |
| Observed demand, units | 1,718 | 1,718 |
| Filled units | 1,642 | 1,645 |
| Fill rate | 95.576% | 95.751% |
| Stockout days / 2,016 item-days | 21 | 21 |
| Stockout-day rate | 1.042% | 1.042% |
| Average closing inventory, units | 64.276 | 64.274 |
| Holding proxy, unit-days | 129,581 | 129,577 |
| Order events | 17 | 16 |
| Ordered units | 395 | 387 |

The forecast-assisted policy filled three more units in this sampled replay, while stockout days stayed equal. Its holding proxy fell by four unit-days and it placed one fewer order. These are small descriptive differences, not a proven operational improvement or monetary saving. The high starting stock limits the number of stockout events. The selected M5 model's 2,016 held-out daily forecasts have MAE 0.792 units, RMSE 1.334 units and WAPE 92.938%. The high WAPE reflects sparse, low-volume demand and limits any claim that forecasting is reliable for every series.

The exact per-scenario table is `policy-results.csv`; per-day reconciliation is `policy-daily.csv`. [The zero-baseline graph](policy-comparison.svg) visualizes fill rate and average closing inventory without a truncated axis. The authenticated research screen offers the same comparison, a scenario-specific inventory graph and CSV, JSON and SVG exports. The JSON export includes source-specific findings and the manifest.

## Independent source evaluations

The other three sources remain distinct from M5 and from each other. Their observations do not become fictitious shared inventory records.

| Source and task | Held-out observation | Actual result | Material limitation |
| --- | --- | --- | --- |
| FreshRetailNet-50K, next-day stockout risk flag from the preceding seven observed stockout days | 360 test series-days, 128 observed stockout days | Precision 40.210%, recall 89.844%; 115 true positives, 171 false positives and 13 false negatives | Sales amount is normalized and censored during stockout. This evaluates a risk flag, not uncensored demand or calibrated stockout probability. |
| DataCo, delivery duration and lateness | 1,684 chronological test records | Scheduled-duration MAE 1.302 days; training-median-duration MAE 1.396 days; 58.610% observed late | The provided `late_risk_label` disagrees with `actual_days > scheduled_days` on 48 records. The Phase 06 adapter contains no supplier identity, so these records cannot establish InventoryMS supplier reliability. |
| UCI Online Retail II, causal 28-day moving average of recorded positive transaction units for 20 codes selected by pre-test volume | 1,820 held-out code-days over 91 dates | MAE 2.256 units/code-day; WAPE 183.761%; 489 return rows excluded | Sampled transactions are not complete exposure or stock availability. A day without a recorded transaction is not proof of zero customer demand. This is supplementary transactional validation only. |

The source-specific detailed counts and machine-readable limitations appear in `source-evaluations.json`. Neither the FreshRetail risk flag nor the UCI transaction baseline was selected on the held-out test. DataCo's training median uses only the chronological training partition. UCI's rolling predictor uses only prior transactions at each test day. The FreshRetail risk flag uses only the preceding seven observed stockout days at each test day.

## Costs and transfer limits

Holding cost is a **unit-day proxy**. No unit carrying price, order setup cost, transport cost, supplier capacity, service penalty, or valid common currency exists across these datasets. Initial stock, lead times and safety units are simulation assumptions. The results cannot justify a live reorder policy or transfer to another supply chain without operational calibration and a new evaluation. The model comparisons from G07 were selected on validation folds; G10 uses its locked test origins and does not retune the model. The G12 supplier reliability, ABC and persistent alert requirements remain open.

## Reproduction and checks

Run `python -m scripts.research.phase10` in the repository virtualenv. It validates Phase 06 and G07 checksums, then writes the deterministic manifest, paired results, daily trace, source evaluations and SVG. `tests/gates/phase10/test_research.py` reruns generation twice byte-for-byte in a temporary directory, checks scenario pairing and inventory conservation, tests future-demand mutation invariance, rejects invalid inputs and tampered artifacts, and exercises authenticated exports. `frontend/e2e/research.spec.ts` verifies real reader and writer browser journeys, data reconciliation, exports, error recovery and responsive themes against an isolated database. Full-page browser captures at four viewports in both themes are in [screenshots](screenshots/).
