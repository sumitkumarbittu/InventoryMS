"""Reproducible, source-specific M5 forecasting experiment.

The recursive predictor never reads an observation after its forecast origin.
"""

from __future__ import annotations

import csv
import json
import math
import platform
import warnings
from collections import defaultdict
from pathlib import Path

import joblib
import numpy as np
import pyarrow.parquet as pq
import sklearn
import xgboost
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from statsmodels.tsa.arima.model import ARIMA
from xgboost import XGBRegressor

from scripts.data.phase06 import sha256

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "datasets/processed/phase06/m5.parquet"
LOCAL = ROOT / "datasets/processed/phase07"
EVIDENCE = ROOT / "engineering/evidence/phase-07"
SEED = 607
HORIZON = 28
VALIDATION_ORIGINS = ("2014-11-15", "2015-03-15", "2015-07-01")
TEST_ORIGINS = ("2015-09-01", "2016-01-01", "2016-04-20")
METHODS = ("naive", "moving_average", "exponential_smoothing", "trend", "seasonal", "ensemble", "arima", "random_forest", "gradient_boosting", "xgboost")


def load_series(path: Path = SOURCE) -> dict[str, dict[str, np.ndarray]]:
    table = pq.read_table(path, columns=["series_id", "date", "observed_sales"])
    grouped: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for row in table.to_pylist():
        grouped[row["series_id"]].append((row["date"], row["observed_sales"]))
    result = {}
    for key, pairs in sorted(grouped.items()):
        pairs.sort()
        dates = np.array([date for date, _ in pairs], dtype="datetime64[D]")
        values = np.array([value for _, value in pairs], dtype=np.float32)
        if len(set(dates.tolist())) != len(dates) or np.any(~np.isfinite(values)) or np.any(values < 0):
            raise ValueError(f"Invalid M5 series: {key}")
        if np.any(np.diff(dates).astype(int) != 1):
            raise ValueError(f"Non-daily M5 series: {key}")
        result[key] = {"dates": dates, "values": values}
    return result


def origin_index(series: dict, origin: str) -> int:
    dates = series["dates"]
    index = int(np.searchsorted(dates, np.datetime64(origin), side="right"))
    if index < 365 or index + HORIZON > len(dates):
        raise ValueError(f"Origin outside supported history: {origin}")
    return index


def baseline(method: str, history: np.ndarray, horizon: int) -> np.ndarray:
    recent = history[-min(len(history), 365):].astype(float)
    if method == "naive":
        values = np.repeat(recent[-1], horizon)
    elif method == "moving_average":
        values = np.repeat(np.mean(recent[-28:]), horizon)
    elif method == "exponential_smoothing":
        level = float(recent[0])
        for value in recent[1:]:
            level = 0.3 * float(value) + 0.7 * level
        values = np.repeat(level, horizon)
    elif method == "trend":
        # Recent weekly means limit noise and make the slope interpretable.
        weekly = np.array([np.mean(recent[i:i + 7]) for i in range(len(recent) - 56, len(recent), 7)])
        slope = float(np.polyfit(np.arange(len(weekly)), weekly, 1)[0]) / 7
        values = np.mean(recent[-7:]) + slope * np.arange(1, horizon + 1)
    elif method == "seasonal":
        values = np.array([np.mean(recent[-28 + (i % 7)::7]) for i in range(horizon)])
    elif method == "ensemble":
        values = np.mean([baseline(name, history, horizon) for name in ("moving_average", "exponential_smoothing", "trend", "seasonal")], axis=0)
    else:
        raise ValueError(method)
    return np.maximum(0, values)


def features(history: np.ndarray, day: np.datetime64, series_number: int) -> list[float]:
    day_number = int((day - np.datetime64("1970-01-01")).astype(int))
    return [float(history[-1]), float(history[-7]), float(np.mean(history[-7:])),
            float(np.mean(history[-28:])), float(day_number % 7), float(series_number)]


def training_matrix(series: dict, origin: str, names: list[str]) -> tuple[np.ndarray, np.ndarray]:
    rows, targets = [], []
    for number, name in enumerate(names):
        item = series[name]
        stop = origin_index(item, origin)
        start = max(28, stop - 365)
        for index in range(start, stop):
            rows.append(features(item["values"][:index], item["dates"][index], number))
            targets.append(float(item["values"][index]))
    return np.asarray(rows, dtype=np.float32), np.asarray(targets, dtype=np.float32)


def make_model(method: str):
    if method == "random_forest":
        return RandomForestRegressor(n_estimators=60, max_depth=10, min_samples_leaf=4, random_state=SEED, n_jobs=1)
    if method == "gradient_boosting":
        return HistGradientBoostingRegressor(max_iter=100, max_leaf_nodes=15, min_samples_leaf=15, random_state=SEED)
    if method == "xgboost":
        return XGBRegressor(n_estimators=100, max_depth=4, learning_rate=0.07, subsample=1,
                            colsample_bytree=1, objective="reg:squarederror", random_state=SEED, n_jobs=2)
    raise ValueError(method)


def recursive(model, history: np.ndarray, start: np.datetime64, number: int, horizon: int) -> np.ndarray:
    known = history.astype(float).tolist()
    result = []
    for step in range(horizon):
        vector = np.asarray([features(np.asarray(known), start + np.timedelta64(step, "D"), number)], dtype=np.float32)
        value = max(0.0, float(model.predict(vector)[0]))
        result.append(value)
        known.append(value)
    return np.asarray(result)


def arima_forecast(history: np.ndarray, horizon: int) -> np.ndarray:
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=UserWarning, module="statsmodels")
        fitted = ARIMA(history[-365:], order=(1, 0, 0)).fit()
    values = np.asarray(fitted.forecast(horizon), dtype=float)
    if not np.all(np.isfinite(values)):
        raise ValueError("ARIMA produced a nonfinite forecast")
    return np.maximum(0, values)


def metrics(actual: np.ndarray, predicted: np.ndarray, history: np.ndarray,
            *, seasonal_scale: float | None = None) -> dict:
    error = predicted - actual
    absolute = np.abs(error)
    nonzero = actual != 0
    seasonal = np.abs(history[7:] - history[:-7])
    mase_denominator = seasonal_scale if seasonal_scale is not None else (float(np.mean(seasonal)) if len(seasonal) else 0.0)
    actual_sum = float(np.sum(np.abs(actual)))
    return {"count": len(actual), "mae": float(np.mean(absolute)), "rmse": float(np.sqrt(np.mean(error**2))),
            "bias": float(np.mean(error)), "mape": float(np.mean(absolute[nonzero] / actual[nonzero]) * 100) if nonzero.any() else None,
            "mape_count": int(nonzero.sum()), "wape": float(np.sum(absolute) / actual_sum * 100) if actual_sum else None,
            "wape_denominator": actual_sum, "mase": float(np.mean(absolute) / mase_denominator) if mase_denominator else None,
            "mase_denominator": mase_denominator}


def choose_model(validation: dict[str, float]) -> str:
    if not validation or any(not math.isfinite(score) for score in validation.values()):
        raise ValueError("Missing or invalid validation scores")
    return min(validation, key=lambda name: (validation[name], METHODS.index(name)))


def pooled_seasonal_scale(series: dict, names: list[str], origin: str) -> float:
    differences = []
    for name in names:
        item = series[name]
        history = item["values"][:origin_index(item, origin)]
        differences.append(np.abs(history[7:] - history[:-7]))
    return float(np.mean(np.concatenate(differences)))


def evaluate_fold(series: dict, names: list[str], origin: str, methods: tuple[str, ...] = METHODS) -> list[dict]:
    fitted = {}
    if any(method in methods for method in ("random_forest", "gradient_boosting", "xgboost")):
        x, y = training_matrix(series, origin, names)
        for method in methods:
            if method in ("random_forest", "gradient_boosting", "xgboost"):
                fitted[method] = make_model(method).fit(x, y)
    rows = []
    for number, name in enumerate(names):
        item = series[name]
        index = origin_index(item, origin)
        history = item["values"][:index]
        actual = item["values"][index:index + HORIZON].astype(float)
        for method in methods:
            if method in fitted:
                predicted = recursive(fitted[method], history, item["dates"][index], number, HORIZON)
            elif method == "arima":
                predicted = arima_forecast(history, HORIZON)
            else:
                predicted = baseline(method, history, HORIZON)
            for step, (truth, estimate) in enumerate(zip(actual, predicted, strict=True)):
                rows.append({"split": "validation" if origin in VALIDATION_ORIGINS else "test", "origin": origin,
                             "series_id": name, "method": method, "horizon_day": step + 1,
                             "actual": float(truth), "prediction": round(float(estimate), 6)})
    return rows


def run() -> dict:
    if not SOURCE.is_file():
        raise FileNotFoundError(SOURCE)
    LOCAL.mkdir(parents=True, exist_ok=True)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    series = load_series()
    names = sorted(series)
    rows = []
    for origin in VALIDATION_ORIGINS:
        rows.extend(evaluate_fold(series, names, origin))
    scores = {}
    validation_scale = pooled_seasonal_scale(series, names, VALIDATION_ORIGINS[0])
    for method in METHODS:
        subset = [row for row in rows if row["method"] == method]
        scores[method] = metrics(np.array([r["actual"] for r in subset]), np.array([r["prediction"] for r in subset]),
                                 np.concatenate([series[name]["values"][:origin_index(series[name], VALIDATION_ORIGINS[0])] for name in names]),
                                 seasonal_scale=validation_scale)
    selected = choose_model({name: result["mae"] for name, result in scores.items()})
    # Calibrate absolute-error bands solely on validation residuals. Coverage is descriptive.
    residuals = [abs(row["actual"] - row["prediction"]) for row in rows if row["method"] == selected]
    radius = float(np.quantile(residuals, 0.9, method="higher"))
    for origin in TEST_ORIGINS:
        rows.extend(evaluate_fold(series, names, origin, (selected,)))
    test_rows = [row for row in rows if row["split"] == "test"]
    coverage = sum(max(0, row["prediction"] - radius) <= row["actual"] <= row["prediction"] + radius for row in test_rows) / len(test_rows)
    with (EVIDENCE / "forecast-results.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    # Persist a final selected model trained on data through the last validation day.
    final_origin = "2015-08-04"
    if selected in ("random_forest", "gradient_boosting", "xgboost"):
        x, y = training_matrix(series, final_origin, names)
        model = make_model(selected).fit(x, y)
        artifact = LOCAL / "selected-model.joblib"
        joblib.dump(model, artifact)
        loaded = joblib.load(artifact)
        if not np.allclose(model.predict(x[:5]), loaded.predict(x[:5])):
            raise RuntimeError("Model reload changed predictions")
    elif selected == "arima":
        models = {}
        for name in names:
            item = series[name]
            index = origin_index(item, final_origin)
            models[name] = ARIMA(item["values"][index - 365:index], order=(1, 0, 0)).fit()
        artifact = LOCAL / "selected-model.joblib"
        joblib.dump(models, artifact)
        loaded = joblib.load(artifact)
        if not np.allclose(models[names[0]].forecast(HORIZON), loaded[names[0]].forecast(HORIZON)):
            raise RuntimeError("ARIMA reload changed predictions")
    else:
        artifact = LOCAL / "selected-model.json"
        artifact.write_text(json.dumps({"method": selected, "horizon": HORIZON, "seed": SEED}) + "\n")
        if json.loads(artifact.read_text())["method"] != selected:
            raise RuntimeError("Model reload failed")
    manifest = {"phase": "07", "source": "M5 only", "source_sha256": sha256(SOURCE),
                "code_sha256": sha256(Path(__file__)), "result_sha256": sha256(EVIDENCE / "forecast-results.csv"),
                "model_sha256": sha256(artifact), "model_local_path": str(artifact.relative_to(ROOT)),
                "seed": SEED, "horizon_days": HORIZON, "series_count": len(names),
                "validation_origins": VALIDATION_ORIGINS, "test_origins": TEST_ORIGINS,
                "validation_metrics": scores, "selected_method": selected, "selection_metric": "pooled MAE",
                "test_metrics": metrics(np.array([r["actual"] for r in test_rows]), np.array([r["prediction"] for r in test_rows]),
                                        np.concatenate([series[name]["values"][:origin_index(series[name], TEST_ORIGINS[0])] for name in names]),
                                        seasonal_scale=pooled_seasonal_scale(series, names, TEST_ORIGINS[0])),
                "interval": {"method": "validation absolute residual 90th percentile, uncalibrated across series",
                             "radius": radius, "test_empirical_coverage": coverage},
                "versions": {"python": platform.python_version(), "numpy": np.__version__, "scikit_learn": sklearn.__version__, "xgboost": xgboost.__version__}}
    (EVIDENCE / "experiment-manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
