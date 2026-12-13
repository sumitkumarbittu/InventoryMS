"""Bounded, source-specific research adapters and leakage-safe feature generation."""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import math
import os
import random
import shutil
import tempfile
from collections import defaultdict, deque
from collections.abc import Iterable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DATASETS = ROOT / "datasets"
SOURCES = ("m5", "freshretail", "dataco", "uci")
MAX_IMPORT_BYTES = 32 * 1024 * 1024


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_manifests(root: Path = DATASETS) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for source in SOURCES:
        manifest_path = root / source / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        if manifest["dataset"] != source or not manifest.get("source"):
            raise ValueError(f"Invalid {source} provenance manifest")
        files = []
        for record in manifest["files"]:
            path = root / source / record["path"]
            if not path.is_file() or path.stat().st_size != record["bytes"]:
                raise ValueError(f"Missing or wrong-sized {source} source file: {record['path']}")
            actual = sha256(path)
            if actual != record["sha256"]:
                raise ValueError(f"Checksum mismatch: {source}/{record['path']}")
            files.append({"path": record["path"], "bytes": record["bytes"], "sha256": actual})
        result[source] = {
            "source": manifest["source"], "version": manifest.get("version"),
            "manifest_sha256": sha256(manifest_path), "files": files,
        }
    return result


def date_value(value: Any) -> str:
    if isinstance(value, dt.datetime):
        return value.date().isoformat()
    if isinstance(value, dt.date):
        return value.isoformat()
    raw = str(value).strip()
    try:
        return dt.datetime.fromisoformat(raw).date().isoformat()
    except ValueError:
        return dt.datetime.strptime(raw, "%m/%d/%Y %H:%M").date().isoformat()


def preview_import(path: Path, *, limit: int = 20) -> dict[str, Any]:
    """Validate a bounded local CSV/XLSX import without retaining sensitive rows."""
    if limit < 1 or limit > 100 or path.stat().st_size > MAX_IMPORT_BYTES:
        raise ValueError("Import preview exceeds bounded size or row limit")
    if path.suffix.lower() == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as stream:
            reader = csv.DictReader(stream)
            if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
                raise ValueError("Missing or duplicate CSV headers")
            rows = [row for _, row in zip(range(limit), reader)]
            columns = reader.fieldnames
    elif path.suffix.lower() == ".xlsx":
        from openpyxl import load_workbook

        workbook = load_workbook(path, read_only=True, data_only=True)
        try:
            values = workbook.active.iter_rows(values_only=True)
            columns = [str(x) if x is not None else "" for x in next(values)]
            if not all(columns) or len(set(columns)) != len(columns):
                raise ValueError("Missing or duplicate Excel headers")
            rows = [dict(zip(columns, row)) for _, row in zip(range(limit), values)]
        finally:
            workbook.close()
    else:
        raise ValueError("Only CSV and XLSX imports are supported")
    if not rows:
        raise ValueError("Import has no data rows")
    return {"sha256": sha256(path), "columns": columns, "sample_rows": len(rows),
            "missing_by_column": {name: sum(row.get(name) in (None, "") for row in rows)
                                  for name in columns}}


def validated_transactions(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Reject invalid dates/quantities and duplicate transaction IDs before import."""
    seen: set[str] = set()
    output = []
    for row in rows:
        key = str(row["record_id"]).strip()
        quantity = float(row["quantity"])
        if not key or key in seen or not math.isfinite(quantity) or quantity <= 0:
            raise ValueError("Blank/duplicate transaction ID or nonpositive quantity")
        seen.add(key)
        output.append({"record_id": key, "date": date_value(row["date"]),
                       "quantity": quantity})
    return output


def import_transactions(path: Path, destination: Path) -> dict[str, Any]:
    """Import a bounded canonical transaction file once, preserving its source hash."""
    preview = preview_import(path)
    required = {"record_id", "date", "quantity"}
    if not required.issubset(preview["columns"]):
        raise ValueError("Import requires record_id, date and quantity")
    if path.suffix.lower() == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as stream:
            rows = validated_transactions(csv.DictReader(stream))
    else:
        from openpyxl import load_workbook

        workbook = load_workbook(path, read_only=True, data_only=True)
        try:
            values = workbook.active.iter_rows(values_only=True)
            columns = [str(x) for x in next(values)]
            rows = validated_transactions(dict(zip(columns, row)) for row in values)
        finally:
            workbook.close()
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / f"{preview['sha256']}.parquet"
    if target.exists():
        return {"source_sha256": preview["sha256"], "rows": len(rows),
                "parquet_sha256": sha256(target), "created": False}
    with tempfile.NamedTemporaryFile(dir=destination, suffix=".parquet", delete=False) as stream:
        temporary = Path(stream.name)
    try:
        parquet_hash = _write_parquet(temporary, rows)
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    return {"source_sha256": preview["sha256"], "rows": len(rows),
            "parquet_sha256": parquet_hash, "created": True}


def export_transactions(source: Path, destination: Path) -> dict[str, Any]:
    """Export only validated canonical columns from a local Parquet import."""
    import pyarrow.parquet as pq

    parquet = pq.ParquetFile(source)
    columns = ["record_id", "date", "quantity"]
    if not set(columns).issubset(parquet.schema.names):
        raise ValueError("Not a canonical transaction import")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", newline="", encoding="utf-8",
                                     dir=destination.parent, delete=False) as stream:
            temporary = Path(stream.name)
            writer = csv.writer(stream)
            writer.writerow(columns)
            rows = 0
            for batch in parquet.iter_batches(batch_size=4096, columns=columns):
                values = batch.to_pydict()
                for index in range(batch.num_rows):
                    writer.writerow(tuple(values[name][index] for name in columns))
                    rows += 1
        os.replace(temporary, destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return {"rows": rows, "sha256": sha256(destination)}


def chronological_splits(dates: Iterable[str]) -> dict[str, str]:
    unique = sorted(set(dates))
    if len(unique) < 10:
        raise ValueError("At least ten observation dates are required")
    train_end = unique[max(0, int(len(unique) * .7) - 1)]
    validation_end = unique[max(1, int(len(unique) * .85) - 1)]
    return {"train_end": train_end, "validation_end": validation_end,
            "test_end": unique[-1]}


def shifted_features(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each feature uses only earlier rows in the same observed series."""
    history: dict[str, deque[float | None]] = defaultdict(lambda: deque(maxlen=28))
    output = []
    for row in sorted(rows, key=lambda r: (r["date"], r["series_id"])):
        prior = history[row["series_id"]]
        recent = list(prior)[-7:]
        known = [x for x in recent if x is not None]
        record = dict(row)
        record["lag_1"] = prior[-1] if len(prior) >= 1 else None
        record["lag_7"] = prior[-7] if len(prior) >= 7 else None
        record["rolling_mean_7"] = sum(known) / len(known) if len(known) == 7 else None
        record["history_complete_7"] = len(known) == 7
        output.append(record)
        prior.append(None if row.get("censored", False) else row["observed_sales"])
    return output


def m5_rows(root: Path, *, series_limit: int = 24) -> list[dict[str, Any]]:
    calendar: dict[str, str] = {}
    with (root / "m5/raw/calendar.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            calendar[row["d"]] = date_value(row["date"])
    result = []
    selected: set[str] = set()
    with (root / "m5/raw/sales_train_evaluation.csv").open(newline="") as stream:
        for index, row in enumerate(csv.DictReader(stream)):
            if index % 1270 or len(selected) >= series_limit:
                continue
            selected.add(row["id"])
            for key, value in row.items():
                if key.startswith("d_") and key in calendar:
                    amount = int(value)
                    if amount < 0:
                        raise ValueError("M5 negative unit sales")
                    result.append({"dataset": "m5", "series_id": row["id"],
                                   "date": calendar[key], "observed_sales": float(amount),
                                   "censored": False, "units": "items"})
    return result


def freshretail_rows(root: Path, *, series_limit: int = 24) -> list[dict[str, Any]]:
    import pyarrow.parquet as pq

    result = []
    selected: set[tuple[int, int]] = set()
    encountered: set[tuple[int, int]] = set()
    columns = ["store_id", "product_id", "dt", "sale_amount", "stock_hour6_22_cnt"]
    for filename in ("train.parquet", "eval.parquet"):
        parquet = pq.ParquetFile(root / "freshretail/raw" / filename)
        for batch in parquet.iter_batches(batch_size=4096, columns=columns):
            values = batch.to_pydict()
            for index in range(batch.num_rows):
                key = (values["store_id"][index], values["product_id"][index])
                if key not in encountered:
                    encountered.add(key)
                    if (len(encountered) - 1) % 2000 == 0 and len(selected) < series_limit:
                        selected.add(key)
                if key not in selected:
                    continue
                sales = values["sale_amount"][index]
                stockout = values["stock_hour6_22_cnt"][index]
                if sales is None or sales < 0 or stockout is None or not 0 <= stockout <= 17:
                    raise ValueError("FreshRetail invalid sales or stockout status")
                result.append({"dataset": "freshretail", "series_id": f"{key[0]}:{key[1]}",
                               "date": date_value(values["dt"][index]),
                               "observed_sales": float(sales), "censored": stockout > 0,
                               "units": "normalized sale amount", "stockout_hours": stockout})
    return result


def dataco_rows(root: Path, *, stride: int = 10) -> list[dict[str, Any]]:
    result = []
    path = root / "dataco/raw/DataCoSupplyChainDataset.csv"
    with path.open(newline="", encoding="latin1") as stream:
        for index, row in enumerate(csv.DictReader(stream)):
            if index % stride:
                continue
            quantity = int(row["Order Item Quantity"])
            if quantity <= 0:
                raise ValueError("DataCo nonpositive item quantity")
            result.append({"dataset": "dataco", "record_id": row["Order Item Id"],
                           "date": date_value(row["order date (DateOrders)"]),
                           "quantity": quantity, "scheduled_days": int(row["Days for shipment (scheduled)"]),
                           "actual_days": int(row["Days for shipping (real)"]),
                           "late_risk_label": int(row["Late_delivery_risk"])})
    return result


def uci_rows(root: Path, *, stride: int = 50) -> list[dict[str, Any]]:
    from openpyxl import load_workbook

    workbook = load_workbook(root / "uci/raw/online_retail_II.xlsx", read_only=True, data_only=True)
    result = []
    fingerprints: set[str] = set()
    try:
        for sheet in workbook.worksheets:
            rows = sheet.iter_rows(values_only=True)
            header = next(rows)
            names = {str(name): i for i, name in enumerate(header)}
            required = ("Invoice", "StockCode", "Quantity", "InvoiceDate", "Price")
            if not all(name in names for name in required):
                raise ValueError("UCI workbook schema changed")
            for index, row in enumerate(rows):
                if index % stride:
                    continue
                fields = {name: row[names[name]] for name in required}
                fingerprint = hashlib.sha256(repr(row).encode()).hexdigest()
                if fingerprint in fingerprints:
                    continue
                fingerprints.add(fingerprint)
                quantity = int(fields["Quantity"])
                price = float(fields["Price"])
                if price < 0:
                    continue
                cancellation = str(fields["Invoice"]).upper().startswith("C") or quantity < 0
                result.append({"dataset": "uci", "invoice": str(fields["Invoice"]),
                               "stock_code": str(fields["StockCode"]),
                               "date": date_value(fields["InvoiceDate"]),
                               "quantity": abs(quantity), "unit_price_gbp": price,
                               "is_return": cancellation, "sheet": sheet.title})
    finally:
        workbook.close()
    return result


def synthetic_inventory(series: Iterable[str], seed: int = 606) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    return [{"dataset": "synthetic", "linked_observed_source": "m5", "series_id": key,
             "supplier_id": f"SIM-S{index % 5 + 1:02d}", "on_hand": rng.randint(20, 120),
             "lead_days": rng.randint(2, 14), "simulated": True}
            for index, key in enumerate(sorted(set(series)))]


def _write_parquet(path: Path, rows: list[dict[str, Any]]) -> str:
    import pyarrow as pa
    import pyarrow.parquet as pq

    if not rows:
        raise ValueError(f"No valid rows for {path.name}")
    table = pa.Table.from_pylist(rows)
    pq.write_table(table, path, compression="zstd", row_group_size=4096)
    return sha256(path)


def generate(root: Path = DATASETS, output: Path | None = None) -> dict[str, Any]:
    """Verify raw inputs and atomically generate small, independent local artifacts."""
    output = output or root / "processed/phase06"
    free = shutil.disk_usage(root).free
    if free < 1024**3:
        raise OSError("Less than 1 GiB free; refuse processing")
    provenance = verify_manifests(root)
    m5 = m5_rows(root)
    fresh = freshretail_rows(root)
    dataco = dataco_rows(root)
    uci = uci_rows(root)
    transformed = {
        "m5": shifted_features(m5), "freshretail": shifted_features(fresh),
        "dataco": dataco, "uci": uci,
        "synthetic_inventory": synthetic_inventory(r["series_id"] for r in m5),
    }
    boundaries = {}
    for name in SOURCES:
        rows = transformed[name]
        split = chronological_splits(row["date"] for row in rows)
        boundaries[name] = split
        for row in rows:
            row["partition"] = ("train" if row["date"] <= split["train_end"] else
                                "validation" if row["date"] <= split["validation_end"] else "test")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="phase06-", dir=output.parent) as temporary:
        staging = Path(temporary)
        sources = {}
        for name, rows in transformed.items():
            destination = staging / f"{name}.parquet"
            digest = _write_parquet(destination, rows)
            dates = [row["date"] for row in rows if "date" in row]
            sources[name] = {"rows": len(rows), "sha256": digest,
                             "bytes": destination.stat().st_size,
                             "date_range": [min(dates), max(dates)] if dates else None,
                             "split": boundaries.get(name),
                             "simulated": name == "synthetic_inventory"}
        exploratory = {}
        for name, rows in transformed.items():
            if name == "synthetic_inventory":
                continue
            by_day: dict[str, float] = defaultdict(float)
            for row in rows:
                if name in ("m5", "freshretail"):
                    value = row["observed_sales"]
                elif name == "dataco":
                    value = row["late_risk_label"]
                else:
                    value = 0 if row["is_return"] else row["quantity"]
                by_day[row["date"]] += value
            exploratory[name] = {
                "measure": {"m5": "observed item sales", "freshretail": "normalized observed sales",
                            "dataco": "late-delivery risk labels", "uci": "positive transaction units"}[name],
                "last_30_observed_dates": [{"date": day, "value": round(value, 4)}
                                           for day, value in sorted(by_day.items())[-30:]],
            }
        quality = {
            "m5": {"zero_observed_sales_rows": sum(row["observed_sales"] == 0 for row in m5),
                   "missing_observed_sales_rows": sum(row["observed_sales"] is None for row in m5)},
            "freshretail": {"zero_observed_sales_rows": sum(row["observed_sales"] == 0 for row in fresh),
                            "stockout_censored_rows": sum(row["censored"] for row in fresh)},
            "dataco": {"late_delivery_risk_labels": sum(row["late_risk_label"] for row in dataco)},
            "uci": {"return_rows": sum(row["is_return"] for row in uci)},
        }
        report = {"source_provenance": provenance, "processed": sources,
                  "quality": quality,
                  "exploratory": exploratory,
                  "available_bytes_before": free, "available_bytes_after": shutil.disk_usage(root).free,
                  "raw_records_uploaded_to_supabase": 0,
                  "rules": {"m5": "unit demand", "freshretail": "normalized sales; stockout censored",
                            "dataco": "logistics transactions; no inventory", "uci": "GBP transactions; returns isolated"}}
        (staging / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        if output.exists():
            old = output / "report.json"
            if old.is_file():
                previous = json.loads(old.read_text())
                if (previous.get("processed") == sources and
                        previous.get("exploratory") == exploratory and
                        previous.get("quality") == quality):
                    return previous
            shutil.rmtree(output)
        os.replace(staging, output)
    return report


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Local Phase 06 data engineering")
    parser.add_argument("command", choices=("verify", "generate", "preview", "import", "export"))
    parser.add_argument("path", nargs="?", type=Path)
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args()
    if arguments.command == "verify":
        result = {name: len(value["files"]) for name, value in verify_manifests().items()}
    elif arguments.command == "generate":
        result = {name: value["rows"] for name, value in generate()["processed"].items()}
    elif arguments.command == "preview" and arguments.path:
        result = preview_import(arguments.path)
    elif arguments.command == "import" and arguments.path and arguments.output:
        result = import_transactions(arguments.path, arguments.output)
    elif arguments.command == "export" and arguments.path and arguments.output:
        result = export_transactions(arguments.path, arguments.output)
    else:
        parser.error("preview requires a path; import/export require a path and --output")
    print(json.dumps(result, indent=2, sort_keys=True))
