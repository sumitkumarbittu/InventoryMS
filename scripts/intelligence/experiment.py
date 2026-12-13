"""Generate bounded Phase 08 decisions from M5 forecasts and simulated stock."""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import date, timedelta
from statistics import pstdev

import pyarrow.parquet as pq

from scripts.data.phase06 import sha256
from scripts.intelligence.phase08 import Forecast, Stock, decide
from scripts.ml.phase07 import EVIDENCE as G07_EVIDENCE
from scripts.ml.phase07 import ROOT

STOCK_FILE = ROOT / "datasets/processed/phase06/synthetic_inventory.parquet"
OUTPUT = ROOT / "engineering/evidence/phase-08/decision-sample.csv"
ORIGIN = date(2015, 9, 1)


def run() -> dict:
    model_manifest = json.loads((G07_EVIDENCE / "experiment-manifest.json").read_text())
    selected = model_manifest["selected_method"]
    with (G07_EVIDENCE / "forecast-results.csv").open(newline="") as stream:
        forecasts = list(csv.DictReader(stream))
    residuals = [float(row["actual"]) - float(row["prediction"]) for row in forecasts
                 if row["split"] == "validation" and row["method"] == selected]
    if not residuals:
        raise ValueError("Missing selected-model validation residuals")
    error_std = pstdev(residuals)
    selected_test = defaultdict(dict)
    for row in forecasts:
        if row["split"] == "test" and row["method"] == selected and row["origin"] == ORIGIN.isoformat():
            selected_test[row["series_id"]][int(row["horizon_day"])] = float(row["prediction"])
    inventory = pq.read_table(STOCK_FILE).to_pylist()
    output = []
    for item in sorted(inventory, key=lambda record: record["series_id"]):
        if item["dataset"] != "synthetic" or item["linked_observed_source"] != "m5" or not item["simulated"]:
            raise ValueError("Inventory fixture identity changed")
        series_id = item["series_id"]
        values = selected_test[series_id]
        if sorted(values) != list(range(1, 29)):
            raise ValueError(f"Incomplete forecast horizon: {series_id}")
        forecast = Forecast("m5", series_id, ORIGIN, ORIGIN + timedelta(days=1),
                            tuple(values[day] for day in range(1, 29)), error_std)
        stock = Stock(int(item["on_hand"]), 0, 0)
        result = decide(stock, forecast, as_of=ORIGIN + timedelta(days=1),
                        lead_days=int(item["lead_days"]))
        output.append({"observed_forecast_source": "m5", "stock_source": "synthetic_phase06",
                       "series_id": series_id, "supplier_id": item["supplier_id"],
                       "simulated_on_hand": stock.on_hand, "simulated_lead_days": item["lead_days"],
                       "validation_residual_std": round(error_std, 6),
                       "reorder_point": result["reorder_point"], "inventory_position": result["inventory_position"],
                       "order_units": result["order_units"], "risk_score": result["risk_score"],
                       "risk_kind": result["risk_kind"], "automatically_ordered": result["automatically_ordered"]})
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(output[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(output)
    return {"rows": len(output), "forecast_results_sha256": sha256(G07_EVIDENCE / "forecast-results.csv"),
            "synthetic_stock_sha256": sha256(STOCK_FILE), "output_sha256": sha256(OUTPUT),
            "error_std": error_std, "suggested_order_count": sum(row["order_units"] > 0 for row in output),
            "positive_risk_count": sum(row["risk_score"] > 0 for row in output),
            "observed_forecast_source": "m5", "stock_source": "synthetic_phase06",
            "supabase_rows_written": 0}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
