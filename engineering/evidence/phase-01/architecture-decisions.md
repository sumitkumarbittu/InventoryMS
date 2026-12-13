# Phase 01 architecture decisions

Observed 2026-12-02 (Asia/Kolkata). See `engineering/decisions/ADR-001.md` for the reviewable decision record.

- Keep legacy Flask, templates, and schema intact while new FastAPI and React smoke services prove the toolchain. Operational migration belongs to later phases.
- Use Python 3.12 and Node.js 24 for the foundation. Python dependencies are fully pinned in `backend/requirements.lock`; npm resolves from `frontend/package-lock.json` with `npm ci`.
- Use server-only `IMS_` environment variables. FastAPI settings do not load the legacy `.env`; production mode rejects missing database URL or secret key. The smoke endpoint does not connect to the database.
- Use Vite's local `/api` proxy. This avoids broad CORS configuration before authentication and deployment choices are settled.
- Keep G00 approval pending. `ci` is automated evidence only and cannot substitute for independent review. The user directed work to move ahead in InventoryMS without recording a fabricated approval.
