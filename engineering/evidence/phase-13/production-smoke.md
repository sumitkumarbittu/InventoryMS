# G13 production smoke and acceptance ledger

**Status: NOT EXECUTED.** No external production URL or host has been provided, provisioned or tested. No paid service was created. No production database, TLS, restart, backup/restore, browser or smoke result is claimed. `CREDENTIAL-01` remains open and blocks release.

The read-only smoke procedure is `scripts/validation/phase13_smoke.py`. When an approved HTTPS origin exists, record: target URL and project ref without secrets; release tag and commit; UTC time; TLS and same-origin routing; `/api/v1/health` and `/api/v1/ready`; invalid-token 401; reader `/session` and dashboard; research/dataset artifact availability; browser role/theme/viewport checks; writer workflow with separately approved exact-ID fixture and cleanup; restart/recovery; DB size and backup restore; command outputs with sensitive values redacted. Record failed checks and limitations, not only passes.

At the final G13 gate, supply `IMS_PRODUCTION_ORIGIN` and `IMS_SMOKE_READER_TOKEN` privately to the test process. The mandatory Phase 13 test replays the external HTTPS smoke and requires recorded `External HTTPS smoke: PASS`, `Restart/recovery: PASS` and `Backup restore: PASS` evidence. These markers must be added only after the corresponding real checks. The script prints statuses without token values.

The local G13 preflight at source commit `f1bbcb7c` passed retained prerequisite checks on 2026-12-06. That result validates earlier gates, not an external release. G13 technical verification and signed production-release acceptance remain pending. No G13 attestation should be prepared as approvable while this ledger is empty or `CREDENTIAL-01` is open.
