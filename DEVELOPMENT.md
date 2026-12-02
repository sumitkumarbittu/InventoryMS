# InventoryMS development foundation

Phase 01 adds a FastAPI smoke service and a React smoke workspace alongside the legacy Flask application. No operational route has migrated yet. Use only this repository for development and upgrades.

## Requirements

- Python 3.12
- Node.js 24
- Git

## Local setup

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.lock
npm --prefix frontend ci
```

On Windows, use the equivalent virtual environment activation path. Dependency locks are `backend/requirements.lock` and `frontend/package-lock.json`; refresh them only as a reviewed dependency change.

## Run

In separate terminals:

```bash
.venv/bin/uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
npm --prefix frontend run dev
```

Open the Vite URL printed by npm. `/api/v1/health` reports FastAPI process availability and `database: not_checked`. The React development server proxies `/api` to FastAPI. The legacy Flask app remains in `app.py`; its existing startup can write demo data when a database connects, so do not point it at production during foundation work.

## Checks

```bash
.venv/bin/ruff check backend tests/gates/phase01
.venv/bin/mypy --strict backend
.venv/bin/python -m pytest tests/gates/phase00 tests/gates/phase01
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend run build
```

The GitHub workflow also runs the configured engineering gate. CI execution proves automated checks only; G00 and G01 still require independent reviews before phase advancement.

## Environment and secrets

Copy `backend/env.example` to an ignored local configuration file only if needed. The FastAPI settings read `IMS_` environment variables and do not automatically load the legacy `.env`. Production settings require `IMS_DATABASE_URL` and `IMS_SECRET_KEY`; the smoke service does not connect to the database. The tracked legacy `.env` was removed from the Phase 01 revision but remains in Git history. Treat any real credential in that history as exposed and rotate it through the provider before use. Never put provider credentials in frontend environment variables.
