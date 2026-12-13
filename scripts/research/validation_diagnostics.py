"""Validation-only M5 error diagnosis; never evaluates or selects on test rows."""

from __future__ import annotations

import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, pvariance

import pyarrow.parquet as pq

from scripts.research.common import EVIDENCE, G07, PROCESSED, ROOT, sha256
from scripts.research.phase10 import write_csv

OUTPUT = EVIDENCE / "validation-diagnostics.json"
PATTERNS = ("smooth", "intermittent", "erratic", "lumpy", "no_observed_demand")
METHODS = ("selected_model", "naive", "seasonal_naive", "seasonal_average")


def demand_pattern(history: list[float]) -> tuple[str, float | None, float | None]:
    """Syntetos-Boylan groups from the last 365 pre-origin observations."""
    if not history or any(not math.isfinite(value) or value < 0 for value in history):
        raise ValueError("Invalid pre-origin demand history")
    recent = history[-365:]
    positives = [value for value in recent if value > 0]
    if not positives:
        return "no_observed_demand", None, None
    adi = len(recent) / len(positives)
    squared_cv = pvariance(positives) / mean(positives) ** 2
    sparse = adi >= 1.32
    variable = squared_cv >= 0.49
    group = "lumpy" if sparse and variable else "intermittent" if sparse else "erratic" if variable else "smooth"
    return group, round(adi, 6), round(squared_cv, 6)


def measures(pairs: list[tuple[float, float]]) -> dict[str, int | float | None]:
    if not pairs or any(not math.isfinite(actual) or not math.isfinite(predicted) or actual < 0 or predicted < 0
                        for actual, predicted in pairs):
        raise ValueError("Invalid validation predictions")
    errors = [predicted - actual for actual, predicted in pairs]
    denominator = sum(actual for actual, _ in pairs)
    zero_days = sum(actual == 0 for actual, _ in pairs)
    nonzero = [(actual, predicted) for actual, predicted in pairs if actual > 0]
    return {"days": len(pairs), "demand_units": round(denominator, 6),
            "zero_days": zero_days, "zero_share": round(zero_days / len(pairs), 6),
            "mae": round(mean(abs(error) for error in errors), 6),
            "rmse": round(math.sqrt(mean(error * error for error in errors)), 6),
            "bias": round(mean(errors), 6),
            "wape": round(sum(abs(error) for error in errors) / denominator * 100, 6) if denominator else None,
            "mape_defined_days": len(nonzero),
            "mape": round(mean(abs(predicted - actual) / actual for actual, predicted in nonzero) * 100, 6)
                    if nonzero else None}


def analyze(history: dict[str, list[tuple[str, float]]], validation_rows: list[dict[str, str]],
            selected: str, origins: list[str]) -> tuple[list[dict], dict]:
    grouped: dict[tuple[str, str, str], dict[int, tuple[float, float]]] = defaultdict(dict)
    for row in validation_rows:
        if row["split"] != "validation":
            raise ValueError("Non-validation row supplied to diagnostic")
        if row["origin"] not in origins or row["method"] not in {selected, "naive", "seasonal"}:
            continue
        key = row["origin"], row["series_id"], row["method"]
        day = int(row["horizon_day"])
        if day in grouped[key]:
            raise ValueError("Duplicate validation prediction")
        grouped[key][day] = float(row["actual"]), float(row["prediction"])
    series = sorted(history)
    expected = {(origin, name, method) for origin in origins for name in series
                for method in (selected, "naive", "seasonal")}
    if set(grouped) != expected:
        raise ValueError("Incomplete validation grid")
    by_method_group: dict[tuple[str, str], list[tuple[float, float]]] = defaultdict(list)
    groups = Counter()
    history_stats: dict[str, dict[str, int | float]] = {}
    for origin in origins:
        for name in series:
            prior = [value for date, value in history[name] if date <= origin]
            if len(prior) < 365:
                raise ValueError("Insufficient pre-origin training history")
            group, adi, cv2 = demand_pattern(prior)
            groups[group] += 1
            history_stats[f"{origin}|{name}"] = {"observed_history_days": len(prior),
                "nonzero_last_365_days": sum(value > 0 for value in prior[-365:]),
                "adi": adi, "cv_squared": cv2, "pattern": group}
            selected_days = grouped[origin, name, selected]
            naive_days = grouped[origin, name, "naive"]
            seasonal_days = grouped[origin, name, "seasonal"]
            if set(selected_days) != set(range(1, 29)) or set(naive_days) != set(selected_days) or set(seasonal_days) != set(selected_days):
                raise ValueError("Incomplete validation horizon")
            for day in range(1, 29):
                actual, estimate = selected_days[day]
                if actual != naive_days[day][0] or actual != seasonal_days[day][0]:
                    raise ValueError("Validation targets disagree across methods")
                if abs(naive_days[day][1] - prior[-1]) > 1e-6:
                    raise ValueError("Recorded naive benchmark does not match origin history")
                for method, prediction in (
                    ("selected_model", estimate), ("naive", naive_days[day][1]),
                    ("seasonal_naive", prior[-7 + ((day - 1) % 7)]),
                    ("seasonal_average", seasonal_days[day][1]),
                ):
                    by_method_group[method, group].append((actual, prediction))
    output = []
    for group in (*PATTERNS, "all"):
        if group != "all" and not groups[group]:
            continue
        for method in METHODS:
            pairs = (by_method_group[method, group] if group != "all" else
                     [pair for pattern in PATTERNS for pair in by_method_group[method, pattern]])
            output.append({"pattern": group, "method": method,
                           "origin_series_pairs": groups[group] if group != "all" else sum(groups.values()),
                           **measures(pairs)})
    return output, {"pattern_counts": dict(sorted(groups.items())), "history_stats": history_stats,
                    "validation_rows_used": sum(len(rows) for rows in grouped.values()),
                    "test_rows_used": 0}


def run() -> dict:
    model = json.loads((G07 / "experiment-manifest.json").read_text())
    if sha256(G07 / "forecast-results.csv") != model["result_sha256"] or sha256(PROCESSED / "m5.parquet") != model["source_sha256"]:
        raise ValueError("G07 lineage checksum mismatch")
    origins = list(model["validation_origins"])
    if not origins or max(origins) >= min(model["test_origins"]):
        raise ValueError("Validation/test chronology invalid")
    selected = model["selected_method"]
    table = pq.read_table(PROCESSED / "m5.parquet", columns=["series_id", "date", "observed_sales"],
                          filters=[("date", "<=", max(origins))])
    history: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for row in table.to_pylist():
        history[row["series_id"]].append((row["date"], float(row["observed_sales"])))
    for records in history.values():
        records.sort()
    validation_rows = []
    with (G07 / "forecast-results.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            if row["split"] == "validation":
                validation_rows.append(row)
    rows, details = analyze(history, validation_rows, selected, origins)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    comparison = EVIDENCE / "validation-by-pattern.csv"
    write_csv(comparison, rows)
    result = {"purpose": "diagnose high held-out WAPE without using held-out test outcomes",
              "selected_model": selected, "validation_origins": origins,
              "history_end_at_or_before": max(origins), "pattern_rule": "last 365 pre-origin days; ADI >= 1.32 is intermittent, positive-demand CV squared >= 0.49 is variable",
              "methods": list(METHODS), "overall": {row["method"]: row for row in rows if row["pattern"] == "all"},
              "pattern_counts": details["pattern_counts"],
              "origin_series_patterns": details["history_stats"],
              "validation_prediction_rows_used": details["validation_rows_used"],
              "test_rows_used": details["test_rows_used"],
              "input_sha256": {str(path.relative_to(ROOT)): sha256(path) for path in
                (PROCESSED / "m5.parquet", G07 / "experiment-manifest.json", G07 / "forecast-results.csv")},
              "comparison_sha256": sha256(comparison), "code_sha256": sha256(Path(__file__))}
    OUTPUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
