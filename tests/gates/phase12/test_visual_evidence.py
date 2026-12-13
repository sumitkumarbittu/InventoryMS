"""Verify all final visual states exist at the recorded content hashes."""

import hashlib
import json
from pathlib import Path


def test_visual_review_package_is_complete_and_unchanged() -> None:
    root = Path(__file__).resolve().parents[3] / "engineering/evidence/phase-12/visual/final"
    manifest = json.loads((root / "manifest.json").read_text())
    names = {item["name"] for item in manifest["files"]}
    assert manifest["environment"] == "isolated_local_synthetic"
    assert manifest["total"] == 64 and len(names) == 64
    for route in ("overview", "products", "warehouses", "suppliers", "orders",
                  "shipments", "datasets", "predictive", "research", "insights"):
        for viewport in ("desktop", "tablet", "mobile"):
            for theme in ("light", "dark"):
                assert f"{route}-{viewport}-{theme}.png" in names
    for state in ("signin-desktop-light", "signin-desktop-dark",
                  "product-form-desktop-light", "supplier-confirmation-desktop-light"):
        assert f"{state}.png" in names
    for item in manifest["files"]:
        assert hashlib.sha256((root / item["name"]).read_bytes()).hexdigest() == item["sha256"]
