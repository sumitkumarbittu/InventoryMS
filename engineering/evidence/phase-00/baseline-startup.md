# Legacy startup attempt

Observed 2026-12-02 (Asia/Kolkata) in the Phase 00 branch. No database was created, migrated, seeded, or queried. The tracked `.env` values were never printed.

## Environment and command

- Local `python3 --version`: Python 3.9.6. `python3 -m pytest --version`: pytest 8.4.2. The kit asks for Python 3.10+; its self-tests and preflight nonetheless ran on 3.9.6. A supported Python version remains an environment prerequisite for later phases.
- Safe startup import: `DATABASE_URL=postgresql://audit:invalid@127.0.0.1:1/inventory_management DEBUG=False PYTHONDONTWRITEBYTECODE=1 python3 -c 'import app; print("Flask import completed")'`
- Exit code: 0. Output reported `Database connection failed: connection to server at "127.0.0.1", port 1 failed: Operation not permitted`, then `Failed to connect to database`, then `Flask import completed`. This deliberately invalid local DSN prevented contact with a real service. The module import does not start the HTTP listener and does not prove a healthy application.

## Source-level reproduction and disposition

- `app.py:24-31` calls `db.connect()` during import and only initializes the schema after a successful connection. `database.py:14-30` uses psycopg2 and `DATABASE_URL`. A real startup with the existing `.env` could write demo data, so no real DSN was used.
- `README.md:9-20,74-114` requires MySQL and lists a MySQL import, while `database_schema.sql:1-9` labels itself PostgreSQL and `database.py:1-27` uses psycopg2. The README's startup instructions cannot be trusted as written.
- `start.sh:58-68` changes into `frontend/`, which does not exist in the tracked tree. The script also runs dependency installation and may copy an environment file, so it was inspected rather than executed. Its failure is deterministic from the missing directory.
- The API and UI require a real database and browser for end-to-end verification. Neither was exercised during Phase 00. Phase 01 should establish safe configuration and test infrastructure; Phases 02-05 should validate data and operational workflows.

## Read-only IMSWeb import attempt

- In a temporary checkout at commit `d7d3d072d36f67f3814e0fb726493ff36d83158f`, ran `DB_HOST=127.0.0.1 DB_PORT=1 DB_USER=audit DB_PASSWORD=invalid DB_NAME=inventory_management DEBUG=False PYTHONDONTWRITEBYTECODE=1 python3 -c 'import app; print("IMSWeb Flask import completed")'`.
- Exit code: 1. Import stopped at `database.py:1` with `ModuleNotFoundError: No module named 'pymysql'`. No database connection was attempted. The checkout contains a tracked `venv/`, but it was not executed. This environment result does not prove the repository cannot start when its declared dependencies are installed.
