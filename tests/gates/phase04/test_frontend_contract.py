"""Phase 04 source and reviewed visual evidence boundaries."""

import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FRONTEND = ROOT / "frontend"
EVIDENCE = ROOT / "engineering/evidence/phase-04"


def test_read_only_routes_are_in_reviewed_openapi_contract() -> None:
    contract = json.loads(
        (ROOT / "engineering/evidence/phase-03/openapi.json").read_text()
    )
    for path in (
        "/api/v1/analytics/dashboard",
        "/api/v1/products",
        "/api/v1/warehouses",
        "/api/v1/vendors",
        "/api/v1/orders",
        "/api/v1/shipments",
    ):
        assert "get" in contract["paths"][path]


def test_fixture_data_does_not_ship_in_frontend_source() -> None:
    source = "\n".join(path.read_text() for path in (FRONTEND / "src").rglob("*.ts*"))
    assert "Fixture Widget" not in source
    assert "phase04-browser-fixture" not in source
    assert "localStorage.setItem('ims-token'" not in source


def test_reviewed_responsive_screenshots_have_expected_viewports() -> None:
    for name, width in (("desktop", 1440), ("tablet", 820), ("mobile", 390)):
        image = (EVIDENCE / f"dashboard-{name}.png").read_bytes()
        assert image[:8] == b"\x89PNG\r\n\x1a\n"
        actual_width, height = struct.unpack(">II", image[16:24])
        assert actual_width == width
        assert height >= 844
