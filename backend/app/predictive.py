"""Authenticated inspection of bounded local forecasting and decision evidence."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from collections import defaultdict
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from scripts.intelligence.phase08 import demand_pattern
from starlette.responses import Response

from backend.app.auth import Principal, require_reader

ROOT = Path(__file__).resolve().parents[2]
G07 = ROOT / "engineering/evidence/phase-07"
G08 = ROOT / "engineering/evidence/phase-08"
G09 = ROOT / "engineering/evidence/phase-09"
router = APIRouter(prefix="/api/v1/predictive", dependencies=[Depends(require_reader)])


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _artifacts() -> tuple[dict[str, Any], list[dict[str, str]], list[dict[str, str]]]:
    try:
        manifest = json.loads((G07 / "experiment-manifest.json").read_text())
        integration = json.loads((G09 / "predictive-manifest.json").read_text())
        forecast_path = G07 / "forecast-results.csv"
        decision_path = G08 / "decision-sample.csv"
        if _sha256(forecast_path) != manifest["result_sha256"] or manifest["result_sha256"] != integration["forecast_result_sha256"]:
            raise ValueError("Forecast evidence checksum mismatch")
        if _sha256(decision_path) != integration["decision_sample_sha256"]:
            raise ValueError("Decision evidence checksum mismatch")
        with forecast_path.open(newline="") as stream:
            forecasts = [row for row in csv.DictReader(stream)
                         if row["split"] == "test" and row["method"] == manifest["selected_method"]
                         and row["origin"] == manifest["test_origins"][0]]
        with decision_path.open(newline="") as stream:
            decisions = list(csv.DictReader(stream))
        if len(forecasts) != manifest["series_count"] * manifest["horizon_days"] or len(decisions) != manifest["series_count"]:
            raise ValueError("Research artifact row count mismatch")
        if {row["series_id"] for row in forecasts} != {row["series_id"] for row in decisions}:
            raise ValueError("Forecast/decision source identity mismatch")
        return manifest, forecasts, decisions
    except (OSError, ValueError, KeyError, IndexError, csv.Error) as exc:
        raise HTTPException(503, "Verified predictive artifacts are unavailable") from exc


@router.get("")
def overview(_principal: Annotated[Principal, Depends(require_reader)]) -> dict[str, Any]:
    manifest, forecasts, decisions = _artifacts()
    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in forecasts:
        grouped[row["series_id"]].append(row)
    items: list[dict[str, Any]] = []
    for decision in sorted(decisions, key=lambda row: row["series_id"]):
        series_id = decision["series_id"]
        forecast_rows = grouped[series_id]
        items.append({"series_id": series_id, "observed_source": "m5", "stock_source": decision["stock_source"],
                      "supplier_id": decision["supplier_id"], "simulated_on_hand": int(decision["simulated_on_hand"]),
                      "simulated_lead_days": int(decision["simulated_lead_days"]),
                      "forecast_28_day_units": round(sum(float(row["prediction"]) for row in forecast_rows), 2),
                      "reorder_point": int(decision["reorder_point"]), "suggested_units": int(decision["order_units"]),
                      "risk_score": float(decision["risk_score"]), "risk_kind": decision["risk_kind"]})
    suppliers: list[dict[str, Any]] = []
    for supplier_id in sorted({item["supplier_id"] for item in items}):
        own = [item for item in items if item["supplier_id"] == supplier_id]
        suppliers.append({"supplier_id": supplier_id, "simulated_item_count": len(own),
                          "observed_delivery_count": 0, "on_time_rate": None,
                          "lead_days_range": [min(row["simulated_lead_days"] for row in own),
                                              max(row["simulated_lead_days"] for row in own)]})
    return {"success": True, "data": {
        "scope": "local_research", "observed_source": "m5", "stock_source": "synthetic_phase06",
        "items": items, "suppliers": suppliers,
        "model": {"selected_method": manifest["selected_method"], "selection_metric": manifest["selection_metric"],
                  "validation_metrics": manifest["validation_metrics"], "test_metrics": manifest["test_metrics"],
                  "interval": manifest["interval"], "horizon_days": manifest["horizon_days"],
                  "validation_origins": manifest["validation_origins"], "test_origins": manifest["test_origins"]},
        "processing": {"state": "complete", "source_hash": manifest["source_sha256"],
                       "forecast_hash": manifest["result_sha256"], "decision_hash": _sha256(G08 / "decision-sample.csv")},
        "notifications": [{"kind": "suggested_review", "series_id": item["series_id"],
                           "message": "Review replenishment suggestion"} for item in items if item["suggested_units"] > 0],
    }}


@router.get("/series/{series_id}")
def series_detail(series_id: str, _principal: Annotated[Principal, Depends(require_reader)]) -> dict[str, Any]:
    manifest, forecasts, decisions = _artifacts()
    if series_id not in {row["series_id"] for row in decisions}:
        raise HTTPException(404, "Unknown research series")
    rows = sorted((row for row in forecasts if row["series_id"] == series_id), key=lambda row: int(row["horizon_day"]))
    radius = float(manifest["interval"]["radius"])
    stock = next(row for row in decisions if row["series_id"] == series_id)
    projected_balance = float(stock["simulated_on_hand"])
    days = []
    for row in rows:
        predicted = float(row["prediction"])
        projected_balance -= predicted
        days.append({"horizon_day": int(row["horizon_day"]), "actual": float(row["actual"]),
                     "predicted": predicted, "lower": max(0, round(predicted - radius, 3)),
                     "upper": round(predicted + radius, 3),
                     "projected_balance_without_orders": round(projected_balance, 2)})
    return {"success": True, "data": {"series_id": series_id, "source": "m5",
        "stock_source": "synthetic_phase06", "origin": manifest["test_origins"][0],
        "interval_method": manifest["interval"]["method"],
        "classification": {"demand_pattern": demand_pattern([float(row["actual"]) for row in rows]),
                           "basis": "held-out 28-day M5 actuals, descriptive only", "abc_class": None,
                           "abc_reason": "M5 subset has no comparable observed unit value"},
        "simulated_initial_on_hand": int(stock["simulated_on_hand"]),
        "days": days}}


@router.get("/decisions.csv")
def export_decisions(_principal: Annotated[Principal, Depends(require_reader)]) -> Response:
    _manifest, _forecasts, decisions = _artifacts()
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(decisions[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(decisions)
    return Response(stream.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="predictive-decisions.csv"'})
