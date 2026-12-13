"""Authenticated, read-only inspection of local research processing evidence."""

import csv
import io
import json
from pathlib import Path
from typing import Annotated, Any, cast

from fastapi import APIRouter, Depends, HTTPException
from starlette.responses import Response

from backend.app.auth import Principal, require_reader

ROOT = Path(__file__).resolve().parents[2]
DATASETS = ROOT / "datasets"
REPORT = DATASETS / "processed/phase06/report.json"
SOURCES = ("m5", "freshretail", "dataco", "uci")

router = APIRouter(prefix="/api/v1/datasets", dependencies=[Depends(require_reader)])


def _report() -> dict[str, Any] | None:
    if not REPORT.is_file():
        return None
    return cast(dict[str, Any], json.loads(REPORT.read_text()))


@router.get("")
def catalog(_principal: Annotated[Principal, Depends(require_reader)]) -> dict[str, object]:
    """Report only observed local metadata and processing status."""
    report = _report()
    sources = []
    for name in SOURCES:
        manifest = DATASETS / name / "manifest.json"
        provenance = json.loads(manifest.read_text()) if manifest.is_file() else None
        processed = report.get("processed", {}).get(name) if report else None
        exploratory = report.get("exploratory", {}).get(name) if report else None
        quality = report.get("quality", {}).get(name) if report else None
        sources.append({"id": name, "provenance": {
            "source": provenance.get("source") if provenance else None,
            "version": provenance.get("version") if provenance else None,
            "files": len(provenance["files"]) if provenance else 0,
        }, "status": "processed" if processed else "not_processed",
            "validation": "manifest_checksums_matched_at_processing" if processed else "not_validated",
            "processed": processed, "exploratory": exploratory, "quality": quality})
    return {"success": True, "data": {"sources": sources,
            "research_location": "local_only", "raw_records_uploaded_to_supabase": 0}}


@router.get("/{source}/export.csv")
def export_summary(source: str, _principal: Annotated[Principal, Depends(require_reader)]) -> Response:
    """Export chart aggregates, never raw or personal research records."""
    if source not in SOURCES:
        raise HTTPException(404, "Unknown dataset")
    report = _report()
    chart = report.get("exploratory", {}).get(source) if report else None
    if chart is None:
        raise HTTPException(409, "Dataset has not been processed")
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(("date", "value", "measure"))
    for point in chart["last_30_observed_dates"]:
        writer.writerow((point["date"], point["value"], chart["measure"]))
    return Response(stream.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{source}-summary.csv"'})
