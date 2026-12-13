"""Reviewable Phase 05 mapping against the preserved legacy API inventory."""

import csv
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = ROOT / "engineering/evidence/phase-05"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def test_every_legacy_operational_method_has_ui_mapping() -> None:
    legacy = read_csv(ROOT / "engineering/evidence/phase-03/api-parity.csv")
    coverage = read_csv(EVIDENCE / "operational-ui-coverage.csv")
    mapped = {(row["api_method"], row["api_path"]) for row in coverage if row["status"] == "implemented"}
    operational = {"vendors", "warehouses", "products", "orders", "shipments"}
    for row in legacy:
        parts = row["path"].split("/")
        if len(parts) > 3 and parts[3] in operational:
            assert (row["method"], row["path"]) in mapped


def test_implemented_ui_paths_exist_in_reviewed_api_contract() -> None:
    paths = json.loads((ROOT / "engineering/evidence/phase-03/openapi.json").read_text())["paths"]
    coverage = read_csv(EVIDENCE / "operational-ui-coverage.csv")
    for row in coverage:
        if row["status"] != "implemented":
            continue
        assert row["api_method"].lower() in paths[row["api_path"]]
        assert (ROOT / row["browser_test"]).is_file()


def test_all_operational_lists_expose_bounded_server_controls() -> None:
    paths = json.loads((ROOT / "engineering/evidence/phase-03/openapi.json").read_text())["paths"]
    for resource in ("products", "vendors", "warehouses", "orders", "shipments"):
        operation = paths[f"/api/v1/{resource}"]["get"]
        params = {item["name"]: item["schema"] for item in operation["parameters"]}
        assert {"page", "page_size", "q", "sort_by", "direction", "filter"} <= params.keys()
        assert params["page"]["minimum"] == 1
        assert params["page_size"]["minimum"] == 1
        assert params["page_size"]["maximum"] == 100
        assert params["q"]["maxLength"] == 100


def test_review_screenshots_cover_desktop_and_mobile() -> None:
    for name, width in (("desktop", 1280), ("mobile", 390)):
        image = (EVIDENCE / f"products-{name}.png").read_bytes()
        assert image[:8] == b"\x89PNG\r\n\x1a\n"
        actual_width, height = struct.unpack(">II", image[16:24])
        assert actual_width == width
        assert height >= 844
