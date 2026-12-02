"""Stable OpenAPI and documented legacy path coverage."""
import csv
import json
from pathlib import Path

from backend.app.main import app

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = ROOT / "engineering/evidence/phase-03"


def test_generated_openapi_matches_reviewed_contract() -> None:
    expected = json.loads((EVIDENCE / "openapi.json").read_text())
    assert app.openapi() == expected


def test_legacy_api_paths_are_accounted_for() -> None:
    with (EVIDENCE / "api-parity.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) >= 30
    assert any(row["status"] == "pending_cutover" for row in rows)
    paths = app.openapi()["paths"]
    for row in rows:
        if row["path"] == "/":
            continue
        assert row["status"] == "implemented"
        assert row["method"].lower() in paths[row["path"]]
