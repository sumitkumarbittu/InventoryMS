"""Chronological M5 policy replay and independent source-specific evaluations.

All research inputs are local artifacts. This module never connects to an
operational database and never creates purchase orders.
"""

from __future__ import annotations

import csv
import json
import math
import platform
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

import pyarrow
import pyarrow.parquet as pq

from scripts.research.common import EVIDENCE, G07, POLICIES, PROCESSED, ROOT, sha256

SEED = 610
HORIZON = 28
REVIEW_COVERAGE_DAYS = 14
SAFETY_UNITS = 2


def csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        raise ValueError(f"No rows for {path.name}")
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def comparison_svg(rows: list[dict]) -> str:
    """Export a zero-baseline comparison graph from the exact CSV rows."""
    groups = {policy: [row for row in rows if row["policy"] == policy] for policy in POLICIES}
    demand = {policy: sum(float(row["demand_units"]) for row in group) for policy, group in groups.items()}
    filled = {policy: sum(float(row["filled_units"]) for row in group) for policy, group in groups.items()}
    unit_days = {policy: sum(float(row["holding_unit_day_proxy"]) for row in group) for policy, group in groups.items()}
    if any(not groups[policy] or not demand[policy] for policy in POLICIES):
        raise ValueError("Cannot graph empty policy results")
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 310" role="img" aria-label="Policy fill rate and average inventory comparison">',
             '<rect width="900" height="310" fill="#ffffff"/>',
             '<style>text{font-family:Arial,sans-serif;fill:#1d2935;font-size:14px}.small{font-size:12px;fill:#526272}.title{font-size:18px;font-weight:700}</style>',
             '<text x="28" y="35" class="title">Historical replenishment comparison</text>',
             '<text x="28" y="58" class="small">72 paired M5 scenarios; observed demand, synthetic stock and lead days</text>']
    for x, heading, values, maximum, unit in (
        (28, "Fill rate", {p: filled[p] / demand[p] * 100 for p in POLICIES}, 100, "%"),
        (468, "Average closing inventory", {p: unit_days[p] / (len(groups[p]) * HORIZON) for p in POLICIES}, 100, " units"),
    ):
        parts.append(f'<text x="{x}" y="105" class="title">{heading}</text>')
        for index, policy in enumerate(POLICIES):
            y = 130 + index * 77
            value = values[policy]
            parts.append(f'<text x="{x}" y="{y}" class="small">{policy.replace("_", " ")}</text>')
            parts.append(f'<rect x="{x}" y="{y + 9}" width="360" height="24" fill="#edf1f3"/>')
            parts.append(f'<rect x="{x}" y="{y + 9}" width="{min(360, value / maximum * 360):.3f}" height="24" fill="{("#253b4b", "#087e82")[index]}"/>')
            parts.append(f'<text x="{x + 365}" y="{y + 28}" class="small">{value:.2f}{unit}</text>')
    parts.append('<text x="28" y="293" class="small">Bars start at zero. Inventory costs use unit-days, not currency.</text></svg>')
    return "\n".join(parts) + "\n"


def replay(demand: list[float], forecast: list[float], initial_stock: int,
           lead_days: int, historical_daily_mean: float, policy: str) -> tuple[dict, list[dict]]:
    """Replay one finite horizon; both policies share the same physical state.

Orders arrive before demand on day t + lead_days. Unsatisfied demand is lost,
not backordered. Inventory position includes eligible incoming orders.
"""
    if policy not in POLICIES or not demand or len(demand) != len(forecast):
        raise ValueError("Invalid policy or demand horizon")
    if initial_stock < 0 or lead_days < 1 or historical_daily_mean < 0:
        raise ValueError("Invalid inventory assumptions")
    if any(not math.isfinite(value) or value < 0 for value in demand + forecast):
        raise ValueError("Demand and forecasts must be finite nonnegative values")
    stock = float(initial_stock)
    arrivals: dict[int, int] = defaultdict(int)
    daily = []
    for day, actual in enumerate(demand):
        received = arrivals.pop(day, 0)
        stock += received
        filled = min(stock, actual)
        stock -= filled
        lost = actual - filled
        ordered = 0
        # No order is issued when its arrival would fall outside evaluation.
        if day + lead_days < len(demand):
            future_start = day + 1
            lead_end = min(len(demand), future_start + lead_days)
            target_end = min(len(demand), lead_end + REVIEW_COVERAGE_DAYS)
            if policy == "forecast_assisted":
                lead_demand = sum(forecast[future_start:lead_end])
                target_demand = sum(forecast[future_start:target_end])
            else:
                lead_demand = historical_daily_mean * (lead_end - future_start)
                target_demand = historical_daily_mean * (target_end - future_start)
            position = stock + sum(arrivals.values())
            if position <= lead_demand + SAFETY_UNITS:
                ordered = max(0, math.ceil(target_demand + SAFETY_UNITS - position))
                if ordered:
                    arrivals[day + lead_days] += ordered
        daily.append({"day": day + 1, "demand": round(actual, 6), "filled": round(filled, 6),
                      "lost": round(lost, 6), "closing_stock": round(stock, 6),
                      "received": received, "ordered": ordered})
    total_demand = sum(row["demand"] for row in daily)
    total_filled = sum(row["filled"] for row in daily)
    result = {"demand_units": round(total_demand, 6), "filled_units": round(total_filled, 6),
              "lost_units": round(sum(row["lost"] for row in daily), 6),
              "fill_rate": round(total_filled / total_demand, 6) if total_demand else None,
              "stockout_days": sum(row["lost"] > 0 for row in daily),
              "stockout_day_rate": round(sum(row["lost"] > 0 for row in daily) / len(daily), 6),
              "average_closing_inventory": round(mean(row["closing_stock"] for row in daily), 6),
              "holding_unit_day_proxy": round(sum(row["closing_stock"] for row in daily), 6),
              "order_count": sum(row["ordered"] > 0 for row in daily),
              "ordered_units": sum(row["ordered"] for row in daily),
              "received_units": sum(row["received"] for row in daily),
              "ending_inventory": round(stock, 6)}
    return result, daily


def m5_experiment() -> tuple[list[dict], list[dict], dict]:
    model = json.loads((G07 / "experiment-manifest.json").read_text())
    if sha256(G07 / "forecast-results.csv") != model["result_sha256"]:
        raise ValueError("G07 forecast checksum mismatch")
    if sha256(PROCESSED / "m5.parquet") != model["source_sha256"]:
        raise ValueError("G07 source checksum mismatch")
    names = set()
    history: dict[str, list[tuple[str, float]]] = defaultdict(list)
    table = pq.read_table(PROCESSED / "m5.parquet", columns=["series_id", "date", "observed_sales"])
    for row in table.to_pylist():
        names.add(row["series_id"])
        history[row["series_id"]].append((row["date"], float(row["observed_sales"])))
    for rows in history.values():
        rows.sort()
    stock = {row["series_id"]: row for row in pq.read_table(PROCESSED / "synthetic_inventory.parquet").to_pylist()}
    if names != set(stock) or any(not row["simulated"] or row["linked_observed_source"] != "m5" for row in stock.values()):
        raise ValueError("Synthetic inventory identity mismatch")
    grouped: dict[tuple[str, str], dict[int, dict[str, str]]] = defaultdict(dict)
    for row in csv_rows(G07 / "forecast-results.csv"):
        if row["split"] != "test" or row["method"] != model["selected_method"]:
            continue
        key = row["origin"], row["series_id"]
        day = int(row["horizon_day"])
        if day in grouped[key]:
            raise ValueError("Duplicate forecast horizon day")
        grouped[key][day] = row
    if set(grouped) != {(origin, name) for origin in model["test_origins"] for name in names}:
        raise ValueError("Incomplete selected-model test grid")
    results, daily_rows = [], []
    actual_all, forecast_all = [], []
    for (origin, name), days in sorted(grouped.items()):
        if set(days) != set(range(1, HORIZON + 1)):
            raise ValueError("Incomplete 28-day forecast")
        prior = [value for date, value in history[name] if date <= origin]
        if len(prior) < 28:
            raise ValueError("Insufficient pre-origin history")
        actual = [float(days[day]["actual"]) for day in range(1, HORIZON + 1)]
        predicted = [float(days[day]["prediction"]) for day in range(1, HORIZON + 1)]
        observed_future = [value for date, value in history[name] if date > origin][:HORIZON]
        if len(observed_future) != HORIZON or any(abs(a - b) > 1e-6 for a, b in zip(actual, observed_future, strict=True)):
            raise ValueError("Forecast actuals do not match source history")
        actual_all.extend(actual)
        forecast_all.extend(predicted)
        fixture = stock[name]
        for policy in POLICIES:
            outcome, days_out = replay(actual, predicted, int(fixture["on_hand"]),
                                       int(fixture["lead_days"]), mean(prior[-28:]), policy)
            results.append({"dataset": "m5", "origin": origin, "series_id": name, "policy": policy,
                            "initial_stock": int(fixture["on_hand"]), "lead_days": int(fixture["lead_days"]),
                            "supplier_id": fixture["supplier_id"], "historical_daily_mean": round(mean(prior[-28:]), 6),
                            **outcome})
            daily_rows.extend({"origin": origin, "series_id": name, "policy": policy, **row} for row in days_out)
    absolute_errors = [abs(estimate - actual) for actual, estimate in zip(actual_all, forecast_all, strict=True)]
    actual_total = sum(actual_all)
    return results, daily_rows, {"selected_method": model["selected_method"],
                                 "test_origins": model["test_origins"], "series_count": len(names),
                                 "forecast_mae": round(mean(absolute_errors), 6),
                                 "forecast_rmse": round(math.sqrt(mean((estimate - actual) ** 2 for actual, estimate in zip(actual_all, forecast_all, strict=True))), 6),
                                 "forecast_wape": round(sum(absolute_errors) / actual_total * 100, 6) if actual_total else None,
                                 "forecast_observations": len(actual_all)}


def freshretail_evaluation() -> dict:
    rows = pq.read_table(PROCESSED / "freshretail.parquet", columns=["series_id", "date", "stockout_hours", "censored", "partition"]).to_pylist()
    series: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        series[row["series_id"]].append(row)
    truth, flags = [], []
    for records in series.values():
        records.sort(key=lambda item: item["date"])
        for index, row in enumerate(records):
            if bool(row["censored"]) != (row["stockout_hours"] > 0):
                raise ValueError("Stockout censoring disagreement")
            if row["partition"] == "test" and index >= 7:
                truth.append(row["stockout_hours"] > 0)
                flags.append(any(previous["stockout_hours"] > 0 for previous in records[index - 7:index]))
    tp = sum(a and b for a, b in zip(truth, flags, strict=True))
    fp = sum(not a and b for a, b in zip(truth, flags, strict=True))
    fn = sum(a and not b for a, b in zip(truth, flags, strict=True))
    return {"dataset": "freshretail", "task": "next-day stockout-risk flag from preceding 7 observed days",
            "test_rows": len(truth), "observed_stockout_rows": sum(truth), "flagged_rows": sum(flags),
            "precision": round(tp / (tp + fp), 6) if tp + fp else None,
            "recall": round(tp / (tp + fn), 6) if tp + fn else None,
            "baseline_all_negative_recall": 0 if sum(truth) else None,
            "true_positive": tp, "false_positive": fp, "false_negative": fn,
            "limitation": "Normalized sales amounts are censored under stockout; no uncensored demand accuracy claim."}


def dataco_evaluation() -> dict:
    rows = pq.read_table(PROCESSED / "dataco.parquet", columns=["date", "scheduled_days", "actual_days", "late_risk_label", "partition"]).to_pylist()
    train = [row for row in rows if row["partition"] == "train"]
    test = [row for row in rows if row["partition"] == "test"]
    if not train or not test or max(row["date"] for row in train) >= min(row["date"] for row in test):
        raise ValueError("DataCo partition is not chronological")
    training_median = median(float(row["actual_days"]) for row in train)
    actual = [float(row["actual_days"]) for row in test]
    scheduled = [float(row["scheduled_days"]) for row in test]
    late = [a > s for a, s in zip(actual, scheduled, strict=True)]
    return {"dataset": "dataco", "task": "delivery-duration and lateness descriptive test",
            "test_rows": len(test), "training_median_actual_days": training_median,
            "scheduled_days_mae": round(mean(abs(a - s) for a, s in zip(actual, scheduled, strict=True)), 6),
            "training_median_days_mae": round(mean(abs(a - training_median) for a in actual), 6),
            "observed_late_rate": round(mean(late), 6),
            "provided_risk_label_rate": round(mean(bool(row["late_risk_label"]) for row in test), 6),
            "risk_label_disagreements": sum(bool(row["late_risk_label"]) != event for row, event in zip(test, late, strict=True)),
            "limitation": "Provided late_risk_label is not identical to actual_days > scheduled_days; no supplier identity in this adapter."}


def uci_evaluation() -> dict:
    rows = pq.read_table(PROCESSED / "uci.parquet", columns=["stock_code", "date", "quantity", "is_return", "partition"]).to_pylist()
    daily: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    test_dates = set()
    for row in rows:
        if row["partition"] == "test":
            test_dates.add(row["date"])
        if not row["is_return"] and row["quantity"] > 0:
            daily[row["stock_code"]][row["date"]] += float(row["quantity"])
    first_test = min(test_dates)
    last_test = max(test_dates)
    # Select products from pre-test volume only. Daily zeroes mean no recorded
    # transactions in this sample, not verified zero demand.
    ranked = sorted(daily, key=lambda code: (-sum(value for date, value in daily[code].items() if date < first_test), code))[:20]
    errors, truth_total = [], 0.0
    import datetime as dt
    for code in ranked:
        current = dt.date.fromisoformat(first_test)
        end = dt.date.fromisoformat(last_test)
        while current <= end:
            day = current.isoformat()
            if day in test_dates:
                prior = [(current - dt.timedelta(days=step)).isoformat() for step in range(1, 29)]
                prediction = mean(daily[code].get(date, 0.0) for date in prior)
                observed = daily[code].get(day, 0.0)
                errors.append(abs(prediction - observed))
                truth_total += observed
            current += dt.timedelta(days=1)
    return {"dataset": "uci", "task": "causal 28-day moving-average transaction-volume validation",
            "test_dates": len(test_dates), "selected_stock_codes": len(ranked), "evaluated_code_days": len(errors),
            "mae_units_per_code_day": round(mean(errors), 6),
            "wape": round(sum(errors) / truth_total * 100, 6) if truth_total else None,
            "observed_positive_units": round(truth_total, 6),
            "returns_excluded": sum(row["is_return"] for row in rows),
            "limitation": "Sampled transactions are not complete inventory demand; zero recorded sales may mean missing exposure."}


def run() -> dict:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    phase06 = json.loads((PROCESSED / "report.json").read_text())
    for name in ("m5", "freshretail", "dataco", "uci", "synthetic_inventory"):
        if sha256(PROCESSED / f"{name}.parquet") != phase06["processed"][name]["sha256"]:
            raise ValueError(f"Phase 06 lineage checksum mismatch: {name}")
    results, daily, m5 = m5_experiment()
    coverage = [freshretail_evaluation(), dataco_evaluation(), uci_evaluation()]
    write_csv(EVIDENCE / "policy-results.csv", results)
    write_csv(EVIDENCE / "policy-daily.csv", daily)
    (EVIDENCE / "policy-comparison.svg").write_text(comparison_svg(results))
    (EVIDENCE / "source-evaluations.json").write_text(json.dumps(coverage, indent=2) + "\n")
    inputs = {str(path.relative_to(ROOT)): sha256(path) for path in
              [PROCESSED / f"{name}.parquet" for name in ("m5", "freshretail", "dataco", "uci", "synthetic_inventory")]
              + [PROCESSED / "report.json", G07 / "experiment-manifest.json", G07 / "forecast-results.csv"]
              + [ROOT / "datasets" / name / "manifest.json" for name in ("m5", "freshretail", "dataco", "uci")]}
    outputs = {name: sha256(EVIDENCE / name) for name in ("policy-results.csv", "policy-daily.csv", "policy-comparison.svg", "source-evaluations.json")}
    manifest = {"experiment": "phase10-historical-replay", "seed": SEED,
                "observed_sources": ["m5", "freshretail", "dataco", "uci"],
                "synthetic_source": "phase06 synthetic inventory and supplier lead days",
                "m5": m5, "policies": list(POLICIES), "scenario_count": len(results) // 2,
                "result_rows": len(results), "daily_rows": len(daily),
                "common_assumptions": {"horizon_days": HORIZON, "review_coverage_days": REVIEW_COVERAGE_DAYS,
                                       "safety_units": SAFETY_UNITS, "arrival": "before demand on order day plus lead days",
                                       "unfilled_demand": "lost sales, no backorders", "cost": "unit-days; no monetary cost assumed",
                                       "orders_after_horizon": "not issued"},
                "input_sha256": inputs, "output_sha256": outputs,
                "code_sha256": sha256(Path(__file__)), "python": platform.python_version(),
                "pyarrow": pyarrow.__version__, "database_writes": 0}
    (EVIDENCE / "simulation-manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
