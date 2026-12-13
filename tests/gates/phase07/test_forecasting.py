import csv
import json
from datetime import date
from pathlib import Path

import numpy as np
import pytest

from scripts.data.phase06 import sha256
from scripts.ml.phase07 import (
    EVIDENCE,
    HORIZON,
    METHODS,
    SOURCE,
    TEST_ORIGINS,
    VALIDATION_ORIGINS,
    baseline,
    choose_model,
    load_series,
    metrics,
    origin_index,
    training_matrix,
)
from scripts.ml.registry import aggregate_daily, load_selected_model, monitor_outcomes


def test_future_mutation_cannot_change_features_or_baseline():
    series = load_series()
    name = min(series)
    item = series[name]
    index = origin_index(item, VALIDATION_ORIGINS[0])
    history = item["values"][:index].copy()
    before = [baseline(method, history, HORIZON) for method in METHODS[:6]]
    matrix, targets = training_matrix(series, VALIDATION_ORIGINS[0], sorted(series))
    item["values"][index:] = 999999
    after = [baseline(method, item["values"][:index], HORIZON) for method in METHODS[:6]]
    mutated_matrix, mutated_targets = training_matrix(series, VALIDATION_ORIGINS[0], sorted(series))
    for left, right in zip(before, after, strict=True):
        np.testing.assert_array_equal(left, right)
    np.testing.assert_array_equal(matrix, mutated_matrix)
    np.testing.assert_array_equal(targets, mutated_targets)


def test_selection_requires_valid_validation_only():
    assert choose_model({"naive": 3, "random_forest": 2}) == "random_forest"
    with pytest.raises(ValueError):
        choose_model({"naive": float("nan")})
    with pytest.raises(ValueError):
        choose_model({})


def test_zero_safe_metrics_and_nonnegative_prediction():
    result = metrics(np.zeros(4), np.ones(4), np.zeros(20))
    assert result["mape"] is None and result["wape"] is None and result["mase"] is None
    assert result["mape_count"] == 0 and result["wape_denominator"] == 0
    for method in METHODS[:6]:
        assert np.all(baseline(method, np.arange(100, dtype=float), HORIZON) >= 0)


def test_real_experiment_evidence_and_common_folds():
    manifest = json.loads((EVIDENCE / "experiment-manifest.json").read_text())
    assert manifest["source_sha256"] == sha256(SOURCE)
    assert manifest["result_sha256"] == sha256(EVIDENCE / "forecast-results.csv")
    assert manifest["selected_method"] == choose_model({name: score["mae"] for name, score in manifest["validation_metrics"].items()})
    assert manifest["model_sha256"] == sha256(Path(__file__).resolve().parents[3] / manifest["model_local_path"])
    with (EVIDENCE / "forecast-results.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert rows and len(rows) == 24 * HORIZON * (len(VALIDATION_ORIGINS) * len(METHODS) + len(TEST_ORIGINS))
    assert {r["method"] for r in rows if r["split"] == "validation"} == set(METHODS)
    assert {r["method"] for r in rows if r["split"] == "test"} == {manifest["selected_method"]}
    assert all(float(r["prediction"]) >= 0 for r in rows)
    for origin in VALIDATION_ORIGINS:
        assert {r["series_id"] for r in rows if r["origin"] == origin} == {r["series_id"] for r in rows if r["origin"] == TEST_ORIGINS[0]}


def test_registry_integrity_and_monitoring(tmp_path):
    manifest, model = load_selected_model()
    assert model is not None and manifest["selected_method"] in METHODS
    tampered = dict(manifest, model_sha256="0" * 64)
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(tampered))
    with pytest.raises(ValueError, match="checksum"):
        load_selected_model(path)
    outcome = monitor_outcomes(np.array([0., 2.]), np.array([0., 4.]), reference_mae=0.5)
    assert outcome["review_required"] and outcome["count"] == 2
    with pytest.raises(ValueError):
        monitor_outcomes(np.array([1.]), np.array([-1.]), reference_mae=1)
    daily = np.ones(35)
    for frequency in ("daily", "weekly", "monthly"):
        result = aggregate_daily(daily, date(2016, 1, 25), frequency=frequency)
        assert sum(item["predicted_units"] for item in result) == 35
    with pytest.raises(ValueError):
        aggregate_daily(np.array([-1.]), date(2016, 1, 1), frequency="weekly")
