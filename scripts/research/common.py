"""Lightweight paths and integrity helpers shared by research generation and API."""

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "datasets/processed/phase06"
G07 = ROOT / "engineering/evidence/phase-07"
EVIDENCE = ROOT / "engineering/evidence/phase-10"
POLICIES = ("fixed_threshold", "forecast_assisted")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
