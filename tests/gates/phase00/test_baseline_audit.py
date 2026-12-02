"""Historical checks against the preserved legacy commit and Phase 00 audit."""
import csv
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASELINE = "ddc7a391dd85e1dcc1a7ddcd348715576bbff75c"
IMSWEB_BASELINE = "d7d3d072d36f67f3814e0fb726493ff36d83158f"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def baseline(path):
    return git("show", f"{BASELINE}:{path}")


def test_preserved_baseline_is_the_recorded_source():
    assert git("rev-parse", "ims-legacy-baseline^{commit}") == BASELINE
    assert git("merge-base", "ims-legacy-baseline", "HEAD") == BASELINE
    audit = (ROOT / "engineering/evidence/phase-00/baseline-audit.md").read_text()
    assert BASELINE in audit
    assert IMSWEB_BASELINE in audit
    assert "only" in audit and "development and upgrades" in audit


def test_inventory_covers_real_legacy_routes_schema_and_ui():
    app = baseline("app.py")
    schema = baseline("database_schema.sql")
    html = baseline("templates/index.html")
    expected = {
        "OPS-01": ("/products", "products", "products"),
        "OPS-02": ("/warehouses", "warehouses", "warehouses"),
        "OPS-03": ("/vendors", "vendors", "vendors"),
        "OPS-04": ("/stock", "stock_levels", "products"),
        "OPS-05": ("/orders", "orders", "orders"),
        "OPS-06": ("/shipments", "shipments", "shipments"),
    }
    path = ROOT / "engineering/evidence/phase-00/parity-inventory.csv"
    with path.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert {row["requirement_id"] for row in rows} == set(expected) | {"ENG-01"}
    for row in rows:
        assert row["observed_status"] != "complete"
        assert row["gap"]
        assert row["imsweb_source"].startswith(f"IMSWeb@{IMSWEB_BASELINE}:")
        assert row["comparison"]
    for req, (route, table, section) in expected.items():
        row = next(row for row in rows if row["requirement_id"] == req)
        assert route in app and "app.py:" in row["backend_reference"]
        assert re.search(rf"CREATE TABLE\s+{table}\s*\(", schema, re.I)
        schema_ref = re.search(r"database_schema\.sql:(\d+)-(\d+)", row["schema_reference"])
        assert schema_ref
        first, last = map(int, schema_ref.groups())
        assert f"CREATE TABLE {table} (" in "\n".join(schema.splitlines()[first - 1:last])
        assert f'id="{section}"' in html
        assert "templates/index.html:" in row["ui_reference"] or req == "OPS-04"
    for table in ("shipment_items", "order_items", "forecasting_data", "sales_history"):
        assert re.search(rf"CREATE TABLE\s+{table}\s*\(", schema, re.I)


def test_audit_records_reproducible_startup_and_unresolved_risks():
    startup = (ROOT / "engineering/evidence/phase-00/baseline-startup.md").read_text()
    audit = (ROOT / "engineering/evidence/phase-00/baseline-audit.md").read_text()
    assert "DATABASE_URL=postgresql://audit:invalid@127.0.0.1:1" in startup
    assert "Exit code: 0" in startup
    assert "Operation not permitted" in startup
    assert "No database was created" in startup and "real DSN" in startup
    for issue in ("Tracked environment file", "Non-atomic writes", "License and attribution"):
        assert issue in audit
    assert "read-only imsweb comparison" in audit.lower()
    assert "31 `/api/v1` route declarations" in audit
    assert "No database contents or backup were inspected" in audit
