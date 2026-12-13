"""Phase 13 preparation checks; external cutover remains a separate gate criterion."""

import json
import os
from pathlib import Path

import pytest
from pydantic import ValidationError

from backend.app.settings import Settings
from scripts.validation.phase13_smoke import run, validate_origin

ROOT = Path(__file__).resolve().parents[3]


def test_production_requires_separate_runtime_login_and_secret():
    with pytest.raises(ValidationError):
        Settings(environment="production", runtime_database_url=None, secret_key=None)
    with pytest.raises(ValidationError):
        Settings(environment="production", runtime_database_url="postgresql://ims_runtime@localhost/db",
                 secret_key="server-only", read_token="shared-reader")


@pytest.mark.parametrize("origin", ["http://example.test", "https://user:pass@example.test",
                                     "https://example.test/api", "https://example.test/?token=x"])
def test_external_smoke_rejects_insecure_or_secret_bearing_target(origin):
    with pytest.raises(ValueError):
        validate_origin(origin)


def test_external_smoke_accepts_https_origin():
    assert validate_origin("https://inventory.example.test/") == "https://inventory.example.test"


def test_release_package_keeps_production_blockers_visible():
    smoke = (ROOT / "engineering/evidence/phase-13/production-smoke.md").read_text()
    runbook = (ROOT / "engineering/evidence/phase-13/deployment-runbook.md").read_text()
    notes = (ROOT / "docs/RELEASE_NOTES.md").read_text()
    defects = {item["id"]: item for item in json.loads((ROOT / "engineering/defects.json").read_text())}
    assert "CREDENTIAL-01" in smoke and "CREDENTIAL-01" in runbook and "CREDENTIAL-01" in notes
    assert defects["CREDENTIAL-01"]["release_blocking"] is True
    assert defects["CREDENTIAL-01"]["status"] in {"open", "closed"}
    if defects["CREDENTIAL-01"]["status"] == "open":
        assert "block" in smoke.lower()
    else:
        assert defects["CREDENTIAL-01"].get("resolution_evidence")


def test_dataset_research_release_excludes_raw_data():
    rights = (ROOT / "docs/DATASET_RIGHTS.md").read_text()
    report = (ROOT / "docs/RESEARCH_REPORT.md").read_text()
    assert "Redistribution permission was not established" in rights
    assert "92.938%" in report
    assert "synthetic" in report.lower()


def test_external_https_smoke_is_live_and_recorded():
    """G13 cannot pass on prepared documents or a closed defect alone."""
    origin = os.environ.get("IMS_PRODUCTION_ORIGIN")
    user_id = os.environ.get("IMS_SMOKE_READER_ID")
    password = os.environ.get("IMS_SMOKE_READER_PASSWORD")
    assert origin and user_id and password, "Set private G13 smoke origin and reader credentials"
    checks = run(validate_origin(origin), user_id, password)
    assert len(checks) == 10
    evidence = (ROOT / "engineering/evidence/phase-13/production-smoke.md").read_text()
    assert "NOT EXECUTED" not in evidence
    assert "External HTTPS smoke: PASS" in evidence
    assert "Restart/recovery: PASS" in evidence
    assert "Backup restore: PASS" in evidence
