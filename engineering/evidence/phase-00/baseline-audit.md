# Phase 00 baseline audit

Observed 2026-12-02 (Asia/Kolkata) in the local InventoryMS checkout. This is a source audit; no production database or hosted deployment was accessed.

## Repository and preservation

- Canonical working repository: InventoryMS, `origin` at `https://github.com/sumitkumarbittu/InventoryMS.git`. Baseline HEAD before kit installation: `ddc7a391dd85e1dcc1a7ddcd348715576bbff75c` (`Change Jekyll source directory to './templates/'`). Local `ims-legacy-baseline` tag points to that commit. Implementation branch: `codex/ims-dek-phase00`. The kit installation commit is `6de5df31bee04b39f90353dae833fff5531bf3f1`.
- A pre-existing `.DS_Store` change was preserved in a named Git stash for clean gate execution. The stash must be restored after the gate work. No application source, schema, or data was changed during this audit.
- No local IMSWeb checkout was found in `/Users/sumitkumar/Documents/GitHub` or within three directory levels of `/Users/sumitkumar`. No IMSWeb remote URL or commit was supplied. Cross-repository parity and its baseline ID remain **unverified**.
- The source map cites a 26-page September 2026 synopsis, MP2026CSE308 (`engineering/requirements/SOURCE_MAP.md`). A 26-page PDF with a matching inventory-forecasting filename exists in Downloads, but its text could not be extracted with the installed tools. Treat its identity and page-level claims as **unverified** until the owner confirms the source. The PDF was not copied into Git.

## InventoryMS source inventory

- Flask routes: `app.py:34-516`, mounted at `/api/v1` by `config.py:13`; root template at `app.py:477-481`. Entities: vendor, warehouse, product and stock, shipment and shipment items, order and order items, forecasting, analytics, and health. See `parity-inventory.csv` for route and UI references.
- Browser UI: `templates/index.html` and `static/js/app.js`. The single page has dashboard, vendors, warehouses, products, shipments, orders, analytics, and forecasting sections. Several edit, delete, and detail actions are placeholders (`static/js/app.js:1170-1198`).
- Schema and data: `database_schema.sql:11-161` defines ten tables: vendors, warehouses, products, stock_levels, shipments, shipment_items, orders, order_items, forecasting_data, and sales_history. It defines low-stock and warehouse-utilization views (`database_schema.sql:178-203`) and demo seed statements (`database_schema.sql:204-222`). The application uses `psycopg2` (`database.py:1-27`), while the SQL contains MySQL syntax that `database.py:80-109` attempts to transform at runtime. No database contents or backup were inspected.
- Forecasting: `forecasting.py:15-176` contains moving average, exponential smoothing, trend, seasonal, and ensemble routines. Analytics: `analytics.py:13-277` contains stock, vendor, warehouse, demand/supply, sales, product, turnover, cost, shipment, and dashboard methods.
- Dependencies: `requirements.txt` pins Flask, Flask-CORS, dotenv, pandas, NumPy, scikit-learn, Matplotlib, Seaborn, Plotly, Werkzeug, and psycopg2-binary. `package.json` has no frontend dependencies. No application tests existed at baseline. The only tracked workflow is `.github/workflows/jekyll-gh-pages.yml`; no application CI gate is configured.

## Defects and risks for later phases

1. **Configuration and startup conflict:** `README.md:9-20,74-114` and `start.sh:16-70` instruct MySQL setup and refer to a missing `frontend/` directory, but `database.py:1-27` connects to PostgreSQL. `database_schema.sql:58-161` also mixes MySQL syntax. Reproduction and environment are in `baseline-startup.md`. Resolve in Phases 01-03.
2. **Tracked environment file:** Git tracks `.env` (verified with `git ls-files .env`); do not print, copy, or commit its values. Determine whether credentials are live, rotate if needed, then remove secrets from history using an agreed plan in Phase 01. This audit makes no claim that the file contains a live secret.
3. **Stock integrity:** `app.py:207-225` rejects zero quantity and does not validate positive quantity or operation. `models.py:187-209` treats every operation other than `add` as subtraction, while inbound shipment creation changes stock and outbound creation does not (`models.py:249-270`). Migration needs explicit movement rules and transactional tests.
4. **Non-atomic writes:** `database.py:22-25,37-57` sets autocommit; `models.py:249-270,309-329` creates a shipment/order and its items through separate calls. A later failure can leave partial data.
5. **UI parity gaps:** `static/js/app.js:1170-1198` advertises edit/delete/detail controls that only show “coming soon.” Verify workflows with browser tests in later phases.
6. **License and attribution:** `README.md:359-361` and `package.json` claim MIT, but no tracked LICENSE file exists. The academic synopsis is external and the baseline contains no confirmed academic attribution. Preserve existing notices and obtain the intended license text and attribution before release.

## Gate and review status

Kit self-tests: `PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m unittest discover -s engineering/kit-tests -v` passed 11 tests. `python3 scripts/validation/gate.py preflight --phase 00` passed on the clean kit commit. These checks prove kit initialization only. IMSWeb parity, live database behavior, trusted backup, synopsis identity, and independent review remain open.
