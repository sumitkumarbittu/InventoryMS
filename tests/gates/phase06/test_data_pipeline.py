"""Phase 06 import, provenance, temporal and actual-source checks."""

import csv
import hashlib
import json
import re
from pathlib import Path

import pyarrow.parquet as pq
import pytest
from openpyxl import Workbook

from backend.app.auth import Principal
from backend.app.datasets import catalog, export_summary
from scripts.data.phase06 import (
    DATASETS,
    SOURCES,
    chronological_splits,
    export_transactions,
    import_transactions,
    preview_import,
    shifted_features,
    synthetic_inventory,
    verify_manifests,
)


def test_actual_source_integrity_and_isolated_outputs() -> None:
    provenance = verify_manifests()
    assert set(provenance) == set(SOURCES)
    report_path = DATASETS / "processed/phase06/report.json"
    report = json.loads(report_path.read_text())
    evidence = json.loads(Path("engineering/evidence/phase-06/dataset-manifest.json").read_text())
    assert evidence["code_sha256"] == hashlib.sha256(Path("scripts/data/phase06.py").read_bytes()).hexdigest()
    assert evidence["local_report_sha256"] == hashlib.sha256(report_path.read_bytes()).hexdigest()
    assert evidence["processed"] == report["processed"]
    assert report["source_provenance"] == provenance
    assert report["raw_records_uploaded_to_supabase"] == 0
    for source in (*SOURCES, "synthetic_inventory"):
        metadata = report["processed"][source]
        path = DATASETS / "processed/phase06" / f"{source}.parquet"
        assert path.is_file()
        assert hashlib.sha256(path.read_bytes()).hexdigest() == metadata["sha256"]
        assert pq.ParquetFile(path).metadata.num_rows == metadata["rows"] > 0
        if source in SOURCES:
            columns = pq.read_table(path, columns=["dataset", "date", "partition"]).to_pydict()
            split = metadata["split"]
            assert set(columns["dataset"]) == {source}
            assert set(columns["partition"]) == {"train", "validation", "test"}
            assert all(("train" if day <= split["train_end"] else
                        "validation" if day <= split["validation_end"] else "test") == part
                       for day, part in zip(columns["date"], columns["partition"]))
    assert report["processed"]["synthetic_inventory"]["simulated"] is True
    assert all(not report["processed"][source]["simulated"] for source in SOURCES)
    assert set(report["exploratory"]) == set(SOURCES)


def test_checksum_mutation_rejected(tmp_path: Path) -> None:
    for source in SOURCES:
        (tmp_path / source).mkdir()
        source_manifest = json.loads((DATASETS / source / "manifest.json").read_text())
        source_manifest["files"] = [{"path": "raw.csv", "bytes": 3,
                                      "sha256": hashlib.sha256(b"abc").hexdigest()}]
        (tmp_path / source / "manifest.json").write_text(json.dumps(source_manifest))
        (tmp_path / source / "raw.csv").write_bytes(b"abc")
    assert len(verify_manifests(tmp_path)) == 4
    (tmp_path / "m5/raw.csv").write_bytes(b"abd")
    with pytest.raises(ValueError, match="Checksum mismatch"):
        verify_manifests(tmp_path)


def test_csv_import_valid_duplicate_invalid_and_idempotent(tmp_path: Path) -> None:
    path = tmp_path / "valid.csv"
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerows((("record_id", "date", "quantity"),
                          ("A", "2024-01-01", 2), ("B", "2024-01-02", 3)))
    assert preview_import(path)["sample_rows"] == 2
    first = import_transactions(path, tmp_path / "out")
    second = import_transactions(path, tmp_path / "out")
    assert first["created"] is True and second["created"] is False
    assert first["parquet_sha256"] == second["parquet_sha256"]
    exported = tmp_path / "roundtrip.csv"
    assert export_transactions(tmp_path / "out" / f"{first['source_sha256']}.parquet", exported)["rows"] == 2
    with exported.open(newline="") as stream:
        assert next(csv.DictReader(stream)) == {"record_id": "A", "date": "2024-01-01", "quantity": "2.0"}
    path.write_text("record_id,date,quantity\nA,2024-01-01,1\nA,2024-01-02,2\n")
    with pytest.raises(ValueError, match="duplicate"):
        import_transactions(path, tmp_path / "out")
    path.write_text("record_id,date,quantity\nA,2024-01-01,0\n")
    with pytest.raises(ValueError, match="nonpositive"):
        import_transactions(path, tmp_path / "out")
    path.write_text("record_id,date,quantity\nA,invalid,2\n")
    with pytest.raises(ValueError):
        import_transactions(path, tmp_path / "out")


def test_excel_import_and_missing_value_preview(tmp_path: Path) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(("record_id", "date", "quantity"))
    sheet.append(("A", "2024-01-01", 2))
    sheet.append(("B", "2024-01-02", 3))
    path = tmp_path / "import.xlsx"
    workbook.save(path)
    assert preview_import(path)["missing_by_column"]["quantity"] == 0
    assert import_transactions(path, tmp_path / "excel")["rows"] == 2


def test_shifted_features_do_not_see_future_or_censored_sales() -> None:
    rows = [{"series_id": "A", "date": f"2024-01-{day:02d}",
             "observed_sales": float(day), "censored": day == 8}
            for day in range(1, 16)]
    baseline = shifted_features(rows)
    mutated = [dict(row) for row in rows]
    mutated[11]["observed_sales"] = 100_000.0
    after = shifted_features(mutated)
    assert [row["lag_1"] for row in baseline[:12]] == [row["lag_1"] for row in after[:12]]
    assert [row["rolling_mean_7"] for row in baseline[:12]] == [row["rolling_mean_7"] for row in after[:12]]
    assert baseline[12]["lag_1"] != after[12]["lag_1"]
    assert baseline[8]["lag_1"] is None
    assert baseline[14]["history_complete_7"] is False
    assert baseline[7]["rolling_mean_7"] == 4.0


def test_chronological_partition_and_synthetic_seed() -> None:
    dates = [f"2024-01-{day:02d}" for day in range(1, 21)]
    split = chronological_splits(dates)
    assert split["train_end"] < split["validation_end"] < split["test_end"]
    with pytest.raises(ValueError, match="ten"):
        chronological_splits(dates[:3])
    first = synthetic_inventory(["B", "A"], seed=606)
    assert first == synthetic_inventory(["A", "B"], seed=606)
    assert all(row["simulated"] and row["dataset"] == "synthetic" for row in first)


def test_research_api_exposes_only_aggregates() -> None:
    principal = Principal(None, "reader", "reader")
    body = catalog(principal)["data"]
    assert body["research_location"] == "local_only"
    assert body["raw_records_uploaded_to_supabase"] == 0
    assert len(body["sources"]) == 4
    assert all(item["status"] == "processed" for item in body["sources"])
    export = export_summary("freshretail", principal)
    assert export.media_type == "text/csv"
    assert export.body.startswith(b"date,value,measure")
    assert b"customer" not in export.body.lower()


def test_dataset_workspace_uses_shared_design_tokens_and_accessible_controls() -> None:
    styles = Path("frontend/src/pages/Datasets.css").read_text()
    page = Path("frontend/src/pages/Datasets.tsx").read_text()
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|gradient\(", styles)
    assert "var(--accent)" in styles and "var(--muted)" in styles
    assert "import './Datasets.css'" in page
    assert 'aria-pressed={selected === item.id}' in page
    assert 'role="img"' in page and 'aria-label={`${measure}' in page
