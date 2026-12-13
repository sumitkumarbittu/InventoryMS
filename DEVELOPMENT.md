# InventoryMS development foundation

FastAPI and React are the active development application. The retired Flask source is archived under `legacy/` and at the `ims-legacy-baseline` tag. Use only this repository for development and upgrades.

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
./start.sh
npm --prefix frontend run dev
```

Open the Vite URL printed by npm. `/api/v1/health` reports FastAPI process availability and `database: not_checked`. The React development server proxies `/api` to FastAPI. The root `app.py` rejects legacy direct launch and WSGI import; the historical implementation remains in `legacy/app.py` and the baseline tag.

## Checks

```bash
.venv/bin/ruff check backend tests/gates/phase01 tests/gates/phase02 tests/gates/phase03
.venv/bin/mypy --strict backend
.venv/bin/python -m pytest tests/gates/phase00 tests/gates/phase01 tests/gates/phase02 tests/gates/phase03
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend run build
```

Run the tests relevant to the change and review the results before merging. Historical release evidence remains under `engineering/`.

## Phase 02 local database checks

Use a disposable PostgreSQL 17 instance and a database role allowed to create and drop temporary databases. Set `IMS_TEST_DATABASE_URL` to its local connection URL, then run:

```bash
IMS_TEST_DATABASE_URL=postgresql+psycopg://postgres:local_password@127.0.0.1:5432/ims_test .venv/bin/python -m pytest tests/gates/phase02
```

The tests create and remove uniquely named `ims_gate_*` databases. For a manual migration, set `IMS_DATABASE_URL` to an explicitly selected database and run `.venv/bin/alembic upgrade head`. A populated schema cannot be downgraded. Remote migrations also require `IMS_ALLOW_REMOTE_MIGRATION=yes`, and should run only after an external backup and review. The source schema mixes PostgreSQL and MySQL syntax; inspect source rows and resolve constraint violations before a real import. The InventoryMS Supabase sandbox is at revision `0004_user_identity` with no imported legacy or provisioned user data. Its connection secret stays in ignored `backend/sandbox.env` with mode 0600 and requires rotation under `CREDENTIAL-01`.

## Phase 03 API preview

FastAPI exposes inventory operations at `/api/v1`. After applying the migrations, run `.venv/bin/python scripts/security/manage_users.py set-password --user-id USER_ID --role writer` from an administrator shell with `IMS_DATABASE_URL` set. Omit `--role` to reset an existing user's password. The command prompts privately and revokes existing sessions on reset. The browser handles session cookies after login. `IMS_RUNTIME_DATABASE_URL` stays server-side. Use `/api/v1/ready` to check PostgreSQL readiness.

The Phase 03 tests use a disposable PostgreSQL database and run with the same `IMS_TEST_DATABASE_URL` setting as Phase 02. The root `start.sh` launches FastAPI, and a real browser test confirms React reaches its API through Vite. The local Mac development cutover is distinct from the external production deployment required at G13. User-level identity remains a later gate requirement. Use the dedicated `ims_runtime` role for FastAPI, not the migration owner.

## Environment and secrets

Copy `backend/env.example` to an ignored local configuration file only if needed. The FastAPI settings read `IMS_` environment variables and do not automatically load the legacy `.env`. Production settings require `IMS_RUNTIME_DATABASE_URL` and `IMS_SECRET_KEY` and reject shared role tokens. The public liveness endpoint does not connect to the database; operational routes and readiness do. The tracked legacy `.env` was removed from the Phase 01 revision but remains in Git history. Treat any real credential in that history as exposed and rotate it through the provider before use. Never put provider credentials in frontend environment variables.
