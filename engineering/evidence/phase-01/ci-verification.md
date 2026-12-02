# Phase 01 CI verification

Observed 2026-12-02 (Asia/Kolkata). `.github/workflows/engineering.yml` defines a clean checkout job that installs locked Python and npm dependencies, runs Ruff, mypy, kit self-tests, and `scripts/validation/gate.py ci` for `engineering/phase-target.json`. It uploads local gate reports with seven-day retention. No privileged secrets are passed to pull request code. The existing Jekyll Pages workflow is preserved.

Local check results are in `setup.md`. GitHub CI success and the intentionally failing fixture branch are **pending external execution**. Do not claim Phase 01 acceptance until both are observed with links and exact commit IDs. No required GitHub status check or branch protection was found on `main` during the Phase 00 review handoff. G00 independent approval remains pending.
