"""Stable OpenAPI and documented legacy path coverage."""
import csv
import json
import subprocess
import sys
from pathlib import Path

from backend.app.main import app

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = ROOT / "engineering/evidence/phase-03"


def test_generated_openapi_matches_reviewed_contract() -> None:
    expected = json.loads((EVIDENCE / "openapi.json").read_text())
    current = app.openapi()
    assert {key: value for key, value in current.items() if key != "paths"} == {
        key: value for key, value in expected.items() if key != "paths"
    }
    assert {path: current["paths"][path] for path in expected["paths"]} == expected["paths"]
    assert set(current["paths"]) == set(expected["paths"])


def test_legacy_api_paths_are_accounted_for() -> None:
    with (EVIDENCE / "api-parity.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) >= 30
    assert all(row["status"] == "implemented" for row in rows)
    assert next(row for row in rows if row["path"] == "/")["fastapi_reference"] == "frontend/src/App.tsx"
    paths = app.openapi()["paths"]
    for row in rows:
        if row["path"] == "/":
            continue
        assert row["status"] == "implemented"
        assert row["method"].lower() in paths[row["path"]]


def test_development_entry_points_retire_flask_and_preserve_baseline() -> None:
    for command in ([sys.executable, "app.py"], [sys.executable, "-c", "import app"]):
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
        assert result.returncode != 0
        assert "retired" in result.stderr
    assert "backend.app.main:app" in (ROOT / "start.sh").read_text()
    assert "flask" not in (ROOT / "requirements.txt").read_text().lower()
    assert "flask" not in (ROOT / "backend/requirements.lock").read_text().lower()
    for name in ("app.py", "requirements.txt"):
        baseline = subprocess.check_output(
            ["git", "show", f"ims-legacy-baseline:{name}"], cwd=ROOT
        )
        assert (ROOT / "legacy" / name).read_bytes() == baseline
