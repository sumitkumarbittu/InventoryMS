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


def test_deferred_g04_limits_remain_required_by_later_gates() -> None:
    registry = {item['id']: item for item in json.loads(
        (ROOT / 'engineering/requirements/registry.json').read_text())}
    expected = {
        '05': {'UI-03', 'UI-04', 'OPS-07'},
        '09': {'UI-06'},
        '10': {'UI-06'},
        '12': {'UI-03', 'UI-04', 'OPS-07', 'UI-05', 'UI-06'},
    }
    for phase, ids in expected.items():
        gate = json.loads((ROOT / f'engineering/gates/G{phase}.json').read_text())
        assert ids <= set(gate['required_ids'])
        assert all(phase in registry[item]['phases'] for item in ids)
    for item in ('UI-03', 'UI-04', 'OPS-07'):
        assert registry[item]['status'] == 'IN_PROGRESS'
        assert registry[item]['implementation_refs']
        assert registry[item]['test_ids']
    assert registry['UI-05']['status'] == 'IN_PROGRESS'
    assert 'frontend/e2e/accessibility.spec.ts' in registry['UI-05']['implementation_refs']
    assert 'tests/gates/phase12/test_visual_evidence.py' in registry['UI-05']['test_ids']
    assert registry['UI-06']['status'] == 'IN_PROGRESS'
    assert any(ref.startswith('tests/gates/phase09/') for ref in registry['UI-06']['test_ids'])
    assert any(ref.startswith('engineering/evidence/phase-09/') for ref in registry['UI-06']['evidence_refs'])
