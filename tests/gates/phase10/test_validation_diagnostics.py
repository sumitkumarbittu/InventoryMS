"""Validation-only diagnostics and protected policy-benchmark regression."""

import hashlib
import json

import pytest

from scripts.research import validation_diagnostics as diagnostic
from scripts.research.common import EVIDENCE


@pytest.mark.parametrize("history,expected", [
    ([1.0] * 365, "smooth"),
    ([0.0] * 300 + [1.0] * 65, "intermittent"),
    ([0.0] * 365, "no_observed_demand"),
    ([1.0, 10.0] * 182 + [1.0], "erratic"),
])
def test_origin_time_demand_pattern(history, expected):
    assert diagnostic.demand_pattern(history)[0] == expected


def test_validation_metrics_preserve_bias_and_undefined_denominator():
    measures = diagnostic.measures([(0.0, 1.0), (0.0, 0.0)])
    assert measures["wape"] is None and measures["mape"] is None
    assert measures["bias"] == 0.5 and measures["zero_share"] == 1.0
    with pytest.raises(ValueError):
        diagnostic.measures([(1.0, float("nan"))])


def test_diagnostics_reject_any_heldout_row():
    with pytest.raises(ValueError, match="Non-validation"):
        diagnostic.analyze({}, [{"split": "test"}], "xgboost", ["2015-07-01"])


def test_reproducible_validation_only_without_mutating_policy_benchmark(tmp_path, monkeypatch):
    protected = [EVIDENCE / name for name in
                 ("simulation-manifest.json", "policy-results.csv", "policy-daily.csv", "policy-comparison.svg")]
    before = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in protected}
    monkeypatch.setattr(diagnostic, "EVIDENCE", tmp_path)
    monkeypatch.setattr(diagnostic, "OUTPUT", tmp_path / "validation-diagnostics.json")
    first = diagnostic.run()
    rows = (tmp_path / "validation-by-pattern.csv").read_bytes()
    second = diagnostic.run()
    assert first == second and rows == (tmp_path / "validation-by-pattern.csv").read_bytes()
    assert first["test_rows_used"] == 0
    assert first["validation_prediction_rows_used"] == 3 * 24 * 28 * 3
    assert sum(first["pattern_counts"].values()) == 72
    assert all(entry["observed_history_days"] >= 365 for entry in first["origin_series_patterns"].values())
    assert first["overall"]["selected_model"]["days"] == 2016
    assert first["overall"]["selected_model"]["zero_share"] > 0.5
    assert before == {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in protected}


def test_committed_diagnostic_integrity():
    result = json.loads((EVIDENCE / "validation-diagnostics.json").read_text())
    actual = hashlib.sha256((EVIDENCE / "validation-by-pattern.csv").read_bytes()).hexdigest()
    assert result["comparison_sha256"] == actual
    assert result["test_rows_used"] == 0
