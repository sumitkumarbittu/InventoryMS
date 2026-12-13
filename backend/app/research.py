"""Read-only, checksum-verified research laboratory API."""

from __future__ import annotations

import csv
import io
import json
from collections import defaultdict
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from scripts.research.common import EVIDENCE, POLICIES, sha256
from starlette.responses import Response

from backend.app.auth import Principal, require_reader

router = APIRouter(prefix="/api/v1/research", dependencies=[Depends(require_reader)])


def _artifacts() -> tuple[dict[str, Any], list[dict[str, str]], list[dict[str, str]], list[dict[str, Any]]]:
    try:
        manifest = json.loads((EVIDENCE / "simulation-manifest.json").read_text())
        for name, expected in manifest["output_sha256"].items():
            if name not in {"policy-results.csv", "policy-daily.csv", "policy-comparison.svg", "source-evaluations.json"}:
                raise ValueError("Unrecognized artifact")
            if sha256(EVIDENCE / name) != expected:
                raise ValueError("Research artifact checksum mismatch")
        with (EVIDENCE / "policy-results.csv").open(newline="") as stream:
            results = list(csv.DictReader(stream))
        with (EVIDENCE / "policy-daily.csv").open(newline="") as stream:
            daily = list(csv.DictReader(stream))
        coverage = json.loads((EVIDENCE / "source-evaluations.json").read_text())
        if len(results) != manifest["result_rows"] or len(daily) != manifest["daily_rows"]:
            raise ValueError("Research artifact row count mismatch")
        if {row["policy"] for row in results} != set(POLICIES):
            raise ValueError("Policy set mismatch")
        return manifest, results, daily, coverage
    except (OSError, ValueError, KeyError, csv.Error, TypeError) as exc:
        raise HTTPException(503, "Verified research artifacts are unavailable") from exc


def summarize(results: list[dict[str, str]]) -> list[dict[str, Any]]:
    summaries = []
    for policy in POLICIES:
        rows = [row for row in results if row["policy"] == policy]
        if not rows:
            raise ValueError("Missing policy results")
        demand = sum(float(row["demand_units"]) for row in rows)
        filled = sum(float(row["filled_units"]) for row in rows)
        days = len(rows) * 28
        summaries.append({"policy": policy, "scenarios": len(rows), "demand_units": demand,
                          "filled_units": filled, "lost_units": demand - filled,
                          "fill_rate": filled / demand if demand else None,
                          "stockout_days": sum(int(row["stockout_days"]) for row in rows),
                          "stockout_day_rate": sum(int(row["stockout_days"]) for row in rows) / days,
                          "average_closing_inventory": sum(float(row["holding_unit_day_proxy"]) for row in rows) / days,
                          "holding_unit_day_proxy": sum(float(row["holding_unit_day_proxy"]) for row in rows),
                          "order_count": sum(int(row["order_count"]) for row in rows),
                          "ordered_units": sum(int(row["ordered_units"]) for row in rows)})
    return summaries


@router.get("")
def overview(_principal: Annotated[Principal, Depends(require_reader)]) -> dict[str, Any]:
    manifest, results, _daily, coverage = _artifacts()
    scenarios = sorted({(row["origin"], row["series_id"]) for row in results})
    return {"success": True, "data": {"scope": "local_research", "manifest": manifest,
        "summary": summarize(results), "scenarios": [{"origin": origin, "series_id": series_id}
                                              for origin, series_id in scenarios],
        "source_evaluations": coverage}}


@router.get("/scenario/{origin}/{series_id}")
def scenario(origin: str, series_id: str,
             _principal: Annotated[Principal, Depends(require_reader)]) -> dict[str, Any]:
    _manifest, results, daily, _coverage = _artifacts()
    matching = [row for row in results if row["origin"] == origin and row["series_id"] == series_id]
    if len(matching) != len(POLICIES):
        raise HTTPException(404, "Unknown research scenario")
    series = defaultdict(list)
    for row in daily:
        if row["origin"] == origin and row["series_id"] == series_id:
            series[row["policy"]].append({key: float(value) if key in
                {"demand", "filled", "lost", "closing_stock"} else int(value)
                for key, value in row.items() if key not in {"origin", "series_id", "policy"}})
    if any(len(series[policy]) != 28 for policy in POLICIES):
        raise HTTPException(503, "Research scenario is incomplete")
    return {"success": True, "data": {"origin": origin, "series_id": series_id,
        "results": matching, "daily": dict(series)}}


@router.get("/report.csv")
def export_report(_principal: Annotated[Principal, Depends(require_reader)]) -> Response:
    _manifest, results, _daily, _coverage = _artifacts()
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(results[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)
    return Response(stream.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="policy-comparison.csv"'})


@router.get("/report.json")
def export_manifest(_principal: Annotated[Principal, Depends(require_reader)]) -> Response:
    manifest, results, _daily, coverage = _artifacts()
    document = {"manifest": manifest, "summary": summarize(results), "source_evaluations": coverage}
    return Response(json.dumps(document, indent=2) + "\n", media_type="application/json",
                    headers={"Content-Disposition": 'attachment; filename="research-report.json"'})


@router.get("/report.svg")
def export_graph(_principal: Annotated[Principal, Depends(require_reader)]) -> Response:
    _artifacts()
    return Response((EVIDENCE / "policy-comparison.svg").read_bytes(), media_type="image/svg+xml",
                    headers={"Content-Disposition": 'attachment; filename="policy-comparison.svg"'})
