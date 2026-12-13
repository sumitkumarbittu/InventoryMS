"""Phase 01 behavior and repository safety checks."""
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.app.main import app
from backend.app.settings import Settings
from scripts.validation.gate import destructive_migration_diff

ROOT = Path(__file__).resolve().parents[3]
BASELINE = "ddc7a391dd85e1dcc1a7ddcd348715576bbff75c"


def test_health_reports_process_only():
    response = TestClient(app).get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {
        "service": "inventory-api",
        "status": "ok",
        "database": "not_checked",
    }
    assert response.headers["content-type"].startswith("application/json")


def test_settings_reject_incomplete_production_config():
    with pytest.raises(ValidationError, match="IMS_DATABASE_URL and IMS_SECRET_KEY"):
        Settings(environment="production", database_url=None, secret_key=None)
    with pytest.raises(ValidationError):
        Settings(environment="invalid")


def test_current_revision_does_not_track_environment_file():
    tracked = subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True).splitlines()
    assert ".env" not in tracked
    assert all(not path.startswith("frontend/.env") for path in tracked)
    assert (ROOT / "backend/env.example").is_file()


def test_baseline_remains_ancestor():
    result = subprocess.run(
        ["git", "merge-base", "--is-ancestor", BASELINE, "HEAD"],
        cwd=ROOT,
        check=False,
    )
    assert result.returncode == 0


def test_migration_risk_classification_distinguishes_constraint_relaxation():
    assert not destructive_migration_diff(
        '+    op.execute("ALTER TABLE ims.orders ALTER COLUMN vendor_id DROP NOT NULL")\n'
        '+    op.execute("ALTER TABLE ims.orders ALTER COLUMN status DROP DEFAULT")\n'
    )
    for sql in ('DROP TABLE ims.orders', 'ALTER TABLE ims.orders DROP COLUMN vendor_id',
                'TRUNCATE ims.orders', 'DELETE FROM ims.orders'):
        assert destructive_migration_diff(f'+    op.execute("{sql}")\n')
    assert not destructive_migration_diff('+++ b/backend/migrations/example.py\n')
