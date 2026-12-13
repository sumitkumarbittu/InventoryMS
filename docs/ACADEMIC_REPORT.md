# AI-Powered Inventory Forecasting and Dynamic Reordering System

**Student:** Tanisha Parveen  
**Supervisor:** Dr. Prabh Deep Singh  
**Institution:** Graphic Era Deemed to be University, Dehradun  
**Project Team ID:** MP2026CSE308

## Scope and implementation

This report reconciles the 26-page September 2026 academic synopsis with the implemented InventoryMS prototype. The synopsis SHA-256 is recorded in `engineering/requirements/SOURCE_MAP.md`; the original PDF remains outside Git. The owner-approved implementation uses FastAPI, React and Supabase PostgreSQL in place of the synopsis's Flask and static frontend proposal. The preserved Flask baseline remains in `legacy/` and tag `ims-legacy-baseline`. This stack change does not change the academic attribution or apply the software MIT license to the synopsis.

The implemented system covers products, suppliers, warehouses, orders, shipments, stock actions, sales and analytics; individual reader/writer identities; private database permissions and audit trails; dataset inspection; statistical and machine-learning forecasting research; stockout and replenishment decision support; persistent alerts; supplier delivery reliability; currency-separated ABC classification; research reports and AI action interfaces without a paid provider. Users retain control of orders. No autonomous ordering, deep learning or heavy optimization is claimed.

## Method and results

The four public research sources were verified and processed independently with chronological partitions. M5 supplied 24 bounded item/store series for forecasting and policy simulation. FreshRetail supplied stockout-aware risk observations, DataCo supplied delivery analytics, and UCI supplied supplementary transaction validation. Synthetic inventory fields were explicitly distinguished from observed demand. The full methods, measured results and limitations are in [research findings](RESEARCH_REPORT.md), with checksum-bound machine-readable evidence in G06, G07 and G10.

The selected M5 XGBoost model recorded held-out MAE 0.792 units per item-day and WAPE 92.938%. Forecast-assisted replay filled three more of 1,718 observed units than fixed threshold, with the same 21 stockout days. This is a small descriptive difference, not a claim of statistically reliable improvement. The experiment lacks common currency-based costs and operational calibration.

## Verification and remaining work

G00–G12 were authorized before Phase 13 preparation. G12 measured functional, security, accessibility, browser and performance outcomes. Its Supabase Sandbox sequential API read/search/write p95 values were 199.625/207.779/349.742 ms over 100 calls each. Ten authenticated users completed 1,000 mixed requests with zero unexpected errors and p95 1,151.991 ms. These are Sandbox measurements, not production service levels. The owner reported the native VoiceOver checklist passed; automated scans alone do not prove complete accessibility.

G13 external deployment, restart/recovery smoke, incident closure and production-release signature remain outstanding. `CREDENTIAL-01` stays open. The [final traceability matrix](../engineering/evidence/phase-13/final-traceability.csv) distinguishes previously verified requirements from the unverified deployment requirement. No unverified production result is presented as completed research or deployment.

## Attribution

The academic synopsis credits Tanisha Parveen, Dr. Prabh Deep Singh, Graphic Era Deemed to be University, Dehradun and team MP2026CSE308. The repository owner separately confirmed ownership and MIT licensing of their software. Third-party dataset terms remain source-specific. See [attribution](../ATTRIBUTION.md) and [dataset rights](DATASET_RIGHTS.md).
