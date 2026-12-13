"""Independent arithmetic and lifecycle checks for Phase 08 decisions."""

import csv
from datetime import date, timedelta

import pytest

from scripts.data.phase06 import sha256
from scripts.intelligence.experiment import OUTPUT, run
from scripts.intelligence.phase08 import (
    AlertStore,
    Forecast,
    Incoming,
    Stock,
    abc_classes,
    decide,
    demand_pattern,
    inventory_position,
    supplier_delivery_reliability,
)

TODAY = date(2026, 12, 5)


def forecast(*, generated_on=TODAY, daily=10.0, error_std=2.0):
    return Forecast("synthetic_fixture", "SIM-001", generated_on, TODAY, (daily,) * 30, error_std)


def test_reorder_arithmetic_and_arrival_eligibility():
    stock = Stock(30, 5, 3, (Incoming(TODAY + timedelta(days=2), 8),
                              Incoming(TODAY + timedelta(days=8), 99)))
    assert inventory_position(stock, as_of=TODAY, through=TODAY + timedelta(days=3)) == 30
    result = decide(stock, forecast(), as_of=TODAY, lead_days=3, review_days=2)
    # Lead demand 30, safety ceil is applied after 1.65*2*sqrt(3)=5.716.
    assert result["lead_time_demand"] == 30
    assert result["reorder_point"] == 36
    assert result["inventory_position"] == 30
    assert result["target_units"] == 56
    assert result["order_units"] == 26
    assert result["risk_score"] == 0 and result["risk_kind"] == "heuristic_not_probability"
    assert not result["automatically_ordered"]
    assert result["expected_arrival"] == (TODAY + timedelta(days=3)).isoformat()
    shortfall = decide(Stock(0, 0, 0), forecast(), as_of=TODAY, lead_days=3)
    assert shortfall["risk_score"] > 0
    assert "projected_shortfall_before_replenishment" in shortfall["reasons"]


def test_no_double_counting_reservations_and_backorders():
    stock = Stock(20, 8, 2)
    assert inventory_position(stock, as_of=TODAY, through=TODAY) == 10
    with pytest.raises(ValueError):
        Stock(4, 5, 0)
    with pytest.raises(ValueError):
        Stock(4, 0, 0, (Incoming(TODAY, -1),))


def test_missing_stale_horizon_and_cap():
    stock = Stock(0, 0, 0)
    assert decide(stock, None, as_of=TODAY, lead_days=2)["reason"] == "missing_forecast"
    assert decide(stock, forecast(generated_on=TODAY - timedelta(days=31)), as_of=TODAY, lead_days=2)["reason"] == "stale_or_future_forecast"
    assert decide(stock, forecast(error_std=None), as_of=TODAY, lead_days=2)["reason"] == "missing_horizon_or_uncertainty"
    capped = decide(stock, forecast(), as_of=TODAY, lead_days=2, max_order_units=5)
    assert capped["order_units"] == 5 and capped["unbounded_order_units"] > 5
    assert "order_cap_applied" in capped["reasons"]
    with pytest.raises(ValueError):
        decide(stock, forecast(), as_of=TODAY, lead_days=0)


def test_supplier_observations_and_abc_demand_grouping():
    assert supplier_delivery_reliability([])["on_time_rate"] is None
    observed = supplier_delivery_reliability([(TODAY, TODAY), (TODAY, TODAY + timedelta(days=2))])
    assert observed == {"sample_count": 2, "on_time_rate": 0.5, "mean_delay_days": 1}
    classes = abc_classes({"a": 80, "b": 15, "c": 5})
    assert classes == {"a": "A", "b": "B", "c": "C"}
    assert demand_pattern([0] * 20) == "no_observed_demand"
    assert demand_pattern([0] * 15 + [1] * 5) == "intermittent"
    assert demand_pattern([2] * 20) == "stable"
    assert demand_pattern([]) == "unknown"


def test_alert_transitions_are_transactional_and_actor_specific(tmp_path):
    store = AlertStore(tmp_path / "alerts.sqlite")
    store.upsert("SIM-001:2026-12-05", source="synthetic_fixture", series_id="SIM-001",
                 risk_score=60, actor="analyst-a")
    assert store.get("SIM-001:2026-12-05")["status"] == "open"
    assert not store.transition("SIM-001:2026-12-05", from_status="acknowledged",
                                to_status="resolved", actor="analyst-b")
    assert store.transition("SIM-001:2026-12-05", from_status="open",
                            to_status="acknowledged", actor="analyst-b")
    store.upsert("SIM-001:2026-12-05", source="synthetic_fixture", series_id="SIM-001",
                 risk_score=65, actor="analyst-d")
    assert store.get("SIM-001:2026-12-05")["actor"] == "analyst-d"
    with pytest.raises(ValueError, match="another source"):
        store.upsert("SIM-001:2026-12-05", source="m5", series_id="SIM-001",
                     risk_score=65, actor="analyst-e")
    assert store.transition("SIM-001:2026-12-05", from_status="acknowledged",
                            to_status="resolved", actor="analyst-c")
    store.upsert("SIM-001:2026-12-05", source="synthetic_fixture", series_id="SIM-001",
                 risk_score=70, actor="analyst-a")
    assert store.get("SIM-001:2026-12-05")["status"] == "resolved"
    assert store.get("SIM-001:2026-12-05")["actor"] == "analyst-c"
    with pytest.raises(ValueError):
        store.transition("SIM-001:2026-12-05", from_status="resolved",
                         to_status="open", actor="analyst-a")


def test_actual_research_fixture_reproduces_without_cross_source_merge():
    before = sha256(OUTPUT)
    report = run()
    assert report["rows"] == 24 and report["output_sha256"] == before
    assert report["supabase_rows_written"] == 0
    with OUTPUT.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 24
    assert all(row["observed_forecast_source"] == "m5" and row["stock_source"] == "synthetic_phase06" for row in rows)
    assert all(row["automatically_ordered"] == "False" for row in rows)
    assert all(row["risk_kind"] == "heuristic_not_probability" for row in rows)
