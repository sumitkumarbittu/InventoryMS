# Phase 00 baseline audit

Observed 2026-12-02 (Asia/Kolkata) in the local InventoryMS checkout. This is a source audit; no production database or hosted deployment was accessed.

## Repository and preservation

- Canonical working repository: InventoryMS, `origin` at `https://github.com/sumitkumarbittu/InventoryMS.git`. Baseline HEAD before kit installation: `ddc7a391dd85e1dcc1a7ddcd348715576bbff75c` (`Change Jekyll source directory to './templates/'`). Local `ims-legacy-baseline` tag points to that commit. A read-only `git ls-remote origin refs/heads/main` on 2026-12-02 returned the same commit, confirming an off-machine Git copy at that time. Neither the local tag nor remote branch has immutable protection verified. Implementation branch: `codex/ims-dek-phase00`. The kit installation commit is `6de5df31bee04b39f90353dae833fff5531bf3f1`.
- A pre-existing `.DS_Store` change was preserved in a named Git stash for clean gate execution and restored afterward. No application source, schema, or data was changed during this audit.
- Read-only comparison repository: `https://github.com/sumitkumarbittu/IMSWeb`, commit `d7d3d072d36f67f3814e0fb726493ff36d83158f` on `main`, fetched into a temporary checkout. The owner confirmed InventoryMS is the **only** repository for development and upgrades. No IMSWeb file or branch was changed.
- The source map cites a September 2026 synopsis, MP2026CSE308 (`engineering/requirements/SOURCE_MAP.md`). The local 26-page PDF `Tanisha_Parveen_AI_Powered_Inventory_Forecasting_Synopsis.pdf` has the exact title and project ID on page 1; pages 7, 11, 13, 16, 20, and 25 contain the mapped baseline, methodology, evaluation, and conclusion material. SHA-256: `f8847b03b1abc0e126889a588cb74c5ad92a27cca86aa5f08436778979be9515`. The PDF contains personal details and was not copied into Git.

## InventoryMS source inventory

- Flask routes: `app.py:34-516`, mounted at `/api/v1` by `config.py:13`; root template at `app.py:477-481`. Entities: vendor, warehouse, product and stock, shipment and shipment items, order and order items, forecasting, analytics, and health. See `parity-inventory.csv` for route and UI references.
- Browser UI: `templates/index.html` and `static/js/app.js`. The single page has dashboard, vendors, warehouses, products, shipments, orders, analytics, and forecasting sections. Several edit, delete, and detail actions are placeholders (`static/js/app.js:1170-1198`).
- Schema and data: `database_schema.sql:11-161` defines ten tables: vendors, warehouses, products, stock_levels, shipments, shipment_items, orders, order_items, forecasting_data, and sales_history. It defines low-stock and warehouse-utilization views (`database_schema.sql:178-203`) and demo seed statements (`database_schema.sql:204-222`). The application uses `psycopg2` (`database.py:1-27`), while the SQL contains MySQL syntax that `database.py:80-109` attempts to transform at runtime. No database contents or backup were inspected.
- Forecasting: `forecasting.py:15-176` contains moving average, exponential smoothing, trend, seasonal, and ensemble routines. Analytics: `analytics.py:13-277` contains stock, vendor, warehouse, demand/supply, sales, product, turnover, cost, shipment, and dashboard methods.
- Dependencies: `requirements.txt` pins Flask, Flask-CORS, dotenv, pandas, NumPy, scikit-learn, Matplotlib, Seaborn, Plotly, Werkzeug, and psycopg2-binary. `package.json` has no frontend dependencies. No application tests existed at baseline. The only tracked workflow is `.github/workflows/jekyll-gh-pages.yml`; no application CI gate is configured.

## Read-only IMSWeb comparison

- The IMSWeb commit has 31 `/api/v1` route declarations and the same ten table names as the InventoryMS baseline. The route signatures and `templates/index.html` bytes match exactly (template SHA-256 `f343c92b8fdbfde560ae371674f43b566ab82df1988baca9123aa5c396a57d55`). The forecasting module and CSS also match byte-for-byte. `parity-inventory.csv` traces each operational capability in both snapshots.
- Its backend remains MySQL: `database.py:1-25` imports PyMySQL; `config.py:8-12` reads `DB_HOST`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, and `DB_PORT`; `models.py:116-176` uses `GROUP_CONCAT` and `ON DUPLICATE KEY UPDATE`. InventoryMS instead uses psycopg2, PostgreSQL aggregates and conflict handling, and schema transformation. `app.py:249-273` in IMSWeb has less shipment input normalization than InventoryMS `app.py:251-285`.
- IMSWeb adds `Procfile`, `RENDER_DEPLOYMENT_GUIDE.md`, and `gunicorn` in `requirements.txt`. Its deployment guide mixes a MySQL URL with a PostgreSQL-looking host (`RENDER_DEPLOYMENT_GUIDE.md:16-18`); this is documentation, not proof of a deployed service. The checkout tracks 20,556 files, mostly under `venv/`. It has no tracked application tests, CI workflow, or standalone LICENSE file. It does not track a `.env` file.
- IMSWeb stock, order, and shipment APIs and tables are source-present. Its `static/js/app.js:1158-1184` has the same vendor/product edit and delete and shipment/order detail placeholders. Both versions apply inbound shipment stock changes but omit outbound stock deduction (`IMSWeb models.py:214-235`; InventoryMS `models.py:249-270`). These are source findings, not live parity proof.

## Defects and risks for later phases

1. **Configuration and startup conflict:** `README.md:9-20,74-114` and `start.sh:16-70` instruct MySQL setup and refer to a missing `frontend/` directory, but `database.py:1-27` connects to PostgreSQL. `database_schema.sql:58-161` also mixes MySQL syntax. Reproduction and environment are in `baseline-startup.md`. Resolve in Phases 01-03.
2. **Tracked environment file:** Git tracks `.env` (verified with `git ls-files .env`); do not print, copy, or commit its values. Determine whether credentials are live, rotate if needed, then remove secrets from history using an agreed plan in Phase 01. This audit makes no claim that the file contains a live secret.
3. **Stock integrity:** `app.py:207-225` rejects zero quantity and does not validate positive quantity or operation. `models.py:187-209` treats every operation other than `add` as subtraction, while inbound shipment creation changes stock and outbound creation does not (`models.py:249-270`). Migration needs explicit movement rules and transactional tests.
4. **Non-atomic writes:** `database.py:22-25,37-57` sets autocommit; `models.py:249-270,309-329` creates a shipment/order and its items through separate calls. A later failure can leave partial data.
5. **UI parity gaps:** `static/js/app.js:1170-1198` advertises edit/delete/detail controls that only show “coming soon.” Verify workflows with browser tests in later phases.
6. **License and attribution:** `README.md:359-361` and `package.json` claim MIT, but no tracked LICENSE file exists. The academic synopsis is external and the baseline contains no confirmed academic attribution. Preserve existing notices and obtain the intended license text and attribution before release.

## Gate and review status

Kit self-tests: `PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m unittest discover -s engineering/kit-tests -v` passed 11 tests. `python3 scripts/validation/gate.py preflight --phase 00` passed on the clean kit commit. Source-level cross-repository parity and synopsis provenance are now documented. Live database behavior, database backup, and independent review remain open; no source audit can establish runtime parity.

## 2026-12-03 rights and preservation addendum

The owner confirmed in the current conversation that they own the original InventoryMS source and academic synopsis and select MIT for the software. Git history attributes the original source commits to Sumit Kumar; README and package.json already claimed MIT. The new root LICENSE records the standard MIT text with Sumit Kumar's original 2025 copyright. ATTRIBUTION.md records the synopsis title-page author and guide, source hash and distinction from software authorship. The exact public academic credit wording still awaits owner confirmation. This addendum does not change the historical fact that the original baseline had no project LICENSE file.

The ignored legacy .env points to a Render PostgreSQL host. On 2026-12-03 a sandboxed read-only TLS attempt could not resolve its hostname. A separate approved read-only attempt resolved the host, but the server closed the TLS connection before any query. The owner is unsure whether the legacy service contains recoverable inventory data. No local database dump exists in the repository. No backup or restoration of real legacy data was possible; the Phase 02 restore drill used synthetic local rows. Keep legacy-data preservation as a human-required decision and do not treat the sandbox schema as a migrated legacy database.

## 2026-12-04 owner disposition

The owner explicitly chose a fresh Supabase PostgreSQL baseline and deferred recovery of the inaccessible legacy Render records. This does not establish whether the legacy database contains recoverable data. No legacy database or backup was modified or deleted. The owner also confirmed MIT for owned source code and provided the exact academic credit in ADR-003 and ATTRIBUTION.md. The academic synopsis remains separate from the software license. See engineering/evidence/phase-00/owner-decisions.md. This owner decision does not substitute for the signed G00 attestation required by the revised gate engine.
