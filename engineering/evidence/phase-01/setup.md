# Phase 01 local setup evidence

Observed 2026-12-02 (Asia/Kolkata) on branch `codex/ims-dek-phase01`. InventoryMS is the only development repository. The Phase 00 commit `2f4f8c240dfc7195b952ee55042b245bb783dd3a` remains an ancestor. G00 independent review is pending, so this is implementation evidence, not authorization to advance the gate.

## Source

- FastAPI smoke endpoint: `backend/app/main.py`, settings validation: `backend/app/settings.py`, pinned transitive dependencies: `backend/requirements.lock`.
- React smoke workspace: `frontend/src/App.tsx`, development proxy: `frontend/vite.config.ts`, strict TypeScript configurations: `frontend/tsconfig.app.json` and `frontend/tsconfig.node.json`, locked dependencies: `frontend/package-lock.json`.
- Development instructions: `DEVELOPMENT.md`. The legacy Flask source is still in place and is not the Phase 01 smoke service.

## Local checks

Environment: bundled Python 3.12.14, Node.js 24.22.1, npm 11.19.1. Command `npm --prefix frontend ci` exited 0 with 0 reported vulnerabilities. `npm --prefix frontend run lint`, `typecheck`, and `build` each exited 0; Vite 8.4.0 built 17 modules. `.venv/bin/ruff check backend tests/gates/phase01` and `.venv/bin/mypy --strict backend` exited 0. `.venv/bin/python -m pytest tests/gates/phase00 tests/gates/phase01 -q` passed 7 tests; FastAPI TestClient emitted one upstream deprecation warning about httpx. `PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m unittest discover -s engineering/kit-tests -q` passed 11 tests.

The FastAPI `/api/v1/health` test asserts `database: not_checked`, so its success does not assert database readiness. The frontend builds successfully; an end-to-end browser and live database smoke remain for later phases. A fresh checkout CI run is pending in `ci-verification.md`.

## Secret handling

`.env` differed from `env.example` and contained a non-placeholder database URL. Its values were not printed or used. `git rm --cached .env` removes it from the Phase 01 revision while preserving the local file; `.gitignore` ignores future environment files. Git history still contains the old file. Credential validity was not checked, and any live credential in history requires provider-side rotation. No frontend bundle includes a database credential.
