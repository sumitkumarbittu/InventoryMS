# Governance and implementation audit, 2026-12-03

## Method

Inspected Git history through commit 651eab87, PROJECT_STATE.json, AGENTS.md, G00–G05 specifications and gate JSON, policies, gate.py, kit tests, requirement registry, CI workflow, source and tests, phase evidence and local gate reports. No prior approval file exists. Historical CI reports for G01–G05 have automated_pass true but mode ci; they are implementation evidence, not gate authorization. G00 had a passing verify report before this policy revision; the changed policy fingerprint requires a new report.

| Phase | Observed implementation | Historical technical evidence | Current disposition |
| --- | --- | --- | --- |
| 00 | Baseline audit, parity inventory, startup attempt, baseline tag | G00 verify passed 3 tests on 651eab87 | Human decisions outstanding: legacy data preservation and exact licensing/academic attribution |
| 01 | FastAPI/React foundation, locks, CI, secret handling | G01 CI passed 4 tests plus lint, typecheck and build | Implemented; sequential re-verification awaits G00 authorization |
| 02 | Native PostgreSQL migrations, local restore, Supabase sandbox schema | G02 CI passed 4 database tests | Partial: no real legacy source reconciliation; runtime role unprovisioned; security permission acceptance required |
| 03 | FastAPI operational routes, token checks, atomic writes | G03 CI passed 9 tests | Partial: legacy Flask cutover remains unverified |
| 04 | React shell, responsive screenshots, browser and accessibility checks | G04 CI passed 3 Python and 4 browser cases | Implemented foundation; human visual acceptance remains required |
| 05 | Operational workspaces and real local backend browser journey | G05 CI passed 3 Python and 1 browser case | Partial: shared-token identity and role-aware UI limitations; final visual acceptance required |
| 06 | No tracked implementation or phase evidence | No G06 verification | Not started; four local research datasets were audited separately and remain ignored by Git |

The historical reports are under .ims-dek/reports, which is ignored. They cannot satisfy a new policy fingerprint. The requirement registry previously marked DB-01, DB-02, SEC-02, API-01, UI-01 and UI-02 NOT_STARTED despite existing source. This revision adds real source, test and evidence references and sets them IN_PROGRESS, without claiming full semantic acceptance.

## Legacy database and rights

The ignored legacy .env contains a PostgreSQL URL for a Render host. A sandboxed read-only TLS attempt with transaction_read_only enabled failed at DNS resolution. An approved external attempt resolved the host, but the server closed the TLS connection before any query. Neither attempt reached table inspection. Local Docker is not running. Repository search found database_schema.sql but no dump, backup or local database file. The owner replied that they are unsure whether recoverable legacy data exists. Do not infer an empty database or run a destructive migration. A real backup and separate restore are required if recoverable data exists. The Phase 02 restore drill used synthetic local rows only.

Git history has README and package.json MIT claims from the early commits and no project LICENSE file before the 2026-12-03 rights addendum. The owner replied that they own the original source and academic synopsis and confirm MIT. The synopsis is cited in engineering/requirements/SOURCE_MAP.md, but exact public credit text has not been supplied. A root LICENSE and ATTRIBUTION.md were then added from the owner confirmation, Git author history, and the verified synopsis title page. Exact public academic credit wording remains owner-controlled.
