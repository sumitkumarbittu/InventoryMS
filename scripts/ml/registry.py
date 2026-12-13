"""Local, checksum-verified research model registry and outcome monitoring."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import joblib
import numpy as np

from scripts.data.phase06 import sha256
from scripts.ml.phase07 import EVIDENCE, ROOT


def load_selected_model(manifest_path: Path = EVIDENCE / "experiment-manifest.json"):
    manifest = json.loads(manifest_path.read_text())
    relative = Path(manifest["model_local_path"])
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Model path escapes local registry")
    artifact = ROOT / relative
    if sha256(artifact) != manifest["model_sha256"]:
        raise ValueError("Model artifact checksum mismatch")
    if artifact.suffix == ".joblib":
        return manifest, joblib.load(artifact)
    return manifest, json.loads(artifact.read_text())


def monitor_outcomes(actual: np.ndarray, predicted: np.ndarray, *, reference_mae: float) -> dict:
    if actual.shape != predicted.shape or not actual.size:
        raise ValueError("Monitoring requires paired outcomes")
    if not np.all(np.isfinite(actual)) or not np.all(np.isfinite(predicted)) or np.any(predicted < 0):
        raise ValueError("Monitoring requires finite, nonnegative forecasts")
    absolute = np.abs(predicted - actual)
    mae = float(np.mean(absolute))
    total = float(np.sum(np.abs(actual)))
    return {"count": int(actual.size), "mae": mae, "bias": float(np.mean(predicted - actual)),
            "wape": float(np.sum(absolute) / total * 100) if total else None,
            "reference_validation_mae": reference_mae,
            "review_required": bool(mae > 1.5 * reference_mae)}


def aggregate_daily(values: np.ndarray, start: date, *, frequency: str) -> list[dict]:
    """Sum daily unit demand into calendar weeks or months without changing source identity."""
    if frequency not in {"daily", "weekly", "monthly"} or np.any(values < 0) or not np.all(np.isfinite(values)):
        raise ValueError("Unsupported frequency or invalid demand")
    buckets: dict[str, float] = {}
    for offset, value in enumerate(values):
        day = start + timedelta(days=offset)
        key = (day.isoformat() if frequency == "daily" else
               (day - timedelta(days=day.weekday())).isoformat() if frequency == "weekly" else
               day.replace(day=1).isoformat())
        buckets[key] = buckets.get(key, 0.0) + float(value)
    return [{"period_start": key, "predicted_units": total} for key, total in buckets.items()]
