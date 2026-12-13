"""Historical replay invariants, source evaluation and authenticated reports."""

import csv
import json
from itertools import pairwise

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from backend.app import research
from scripts.research import phase10
from tests.gates.phase03.test_operations import client, engine  # noqa: F401
from tests.gates.phase05.test_identity import _header, _issue


def test_replay_conserves_stock_and_loses_unfilled_demand():
    outcome, days = phase10.replay([2.0] * 5, [2.0] * 5, 0, 1, 2.0, "fixed_threshold")
    assert outcome["demand_units"] == 10
    assert outcome["filled_units"] == 8
    assert outcome["lost_units"] == 2
    assert outcome["fill_rate"] == 0.8
    assert outcome["stockout_days"] == 1
    assert days[0]["lost"] == 2 and days[0]["ordered"] > 0
    for before, after in pairwise(days):
        assert after["closing_stock"] == pytest.approx(before["closing_stock"] + after["received"] - after["filled"])


def test_future_demand_cannot_change_earlier_orders():
    actual = [3.0] * 28
    forecast = [4.0] * 28
    for policy in phase10.POLICIES:
        first, early = phase10.replay(actual, forecast, 6, 3, 3.0, policy)
        changed, late = phase10.replay(actual[:10] + [50.0] * 18, forecast, 6, 3, 3.0, policy)
        assert early[:10] == late[:10]
        assert first["demand_units"] != changed["demand_units"]
        assert phase10.replay(actual, forecast, 6, 3, 3.0, policy) == (first, early)


@pytest.mark.parametrize("demand, forecast, stock, lead, history, policy", [
    ([1.0], [1.0, 2.0], 1, 1, 1, "fixed_threshold"),
    ([1.0], [1.0], -1, 1, 1, "fixed_threshold"),
    ([1.0], [float("nan")], 1, 1, 1, "forecast_assisted"),
    ([1.0], [1.0], 1, 0, 1, "fixed_threshold"),
    ([1.0], [1.0], 1, 1, 1, "unknown"),
])
def test_invalid_simulation_inputs_fail(demand, forecast, stock, lead, history, policy):
    with pytest.raises(ValueError):
        phase10.replay(demand, forecast, stock, lead, history, policy)


def test_generation_reproducible_and_all_sources_separate(tmp_path, monkeypatch):
    monkeypatch.setattr(phase10, "EVIDENCE", tmp_path)
    first = phase10.run()
    first_files = {name: (tmp_path / name).read_bytes() for name in
                   ("policy-results.csv", "policy-daily.csv", "policy-comparison.svg", "source-evaluations.json", "simulation-manifest.json")}
    second = phase10.run()
    assert first == second
    assert first_files == {name: (tmp_path / name).read_bytes() for name in first_files}
    assert first["scenario_count"] == 72 and first["result_rows"] == 144
    assert first["daily_rows"] == 4032 and first["database_writes"] == 0
    assert set(first["observed_sources"]) == {"m5", "freshretail", "dataco", "uci"}
    with (tmp_path / "policy-results.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    paired = {}
    for row in rows:
        key = row["origin"], row["series_id"]
        paired.setdefault(key, []).append(row)
    assert len(paired) == 72
    for pair in paired.values():
        assert {row["policy"] for row in pair} == set(phase10.POLICIES)
        for name in ("demand_units", "initial_stock", "lead_days", "supplier_id"):
            assert pair[0][name] == pair[1][name]
    sources = json.loads(first_files["source-evaluations.json"])
    assert [row["dataset"] for row in sources] == ["freshretail", "dataco", "uci"]
    assert sources[0]["test_rows"] > 0 and sources[0]["observed_stockout_rows"] > 0
    assert sources[1]["risk_label_disagreements"] > 0
    assert sources[2]["returns_excluded"] > 0


def test_reader_report_and_checksum_fail_closed(client: TestClient, engine: Engine, tmp_path, monkeypatch):  # noqa: F811
    reader = _issue(engine, "research-phase10-reader", "reader")
    writer = _issue(engine, "research-phase10-writer", "writer")
    assert client.get("/api/v1/research").status_code == 401
    response = client.get("/api/v1/research", headers=_header(reader))
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["scope"] == "local_research" and len(data["summary"]) == 2
    assert len(data["scenarios"]) == 72
    assert data["summary"][0]["demand_units"] == data["summary"][1]["demand_units"]
    scenario = data["scenarios"][0]
    detail = client.get(f"/api/v1/research/scenario/{scenario['origin']}/{scenario['series_id']}",
                        headers=_header(reader))
    assert detail.status_code == 200
    assert all(len(rows) == 28 for rows in detail.json()["data"]["daily"].values())
    assert client.get("/api/v1/research/scenario/2000-01-01/unknown", headers=_header(reader)).status_code == 404
    csv_response = client.get("/api/v1/research/report.csv", headers=_header(reader))
    json_response = client.get("/api/v1/research/report.json", headers=_header(writer))
    svg_response = client.get("/api/v1/research/report.svg", headers=_header(reader))
    assert csv_response.status_code == json_response.status_code == svg_response.status_code == 200
    assert csv_response.text.count("\n") == 145
    assert json_response.json()["summary"] == data["summary"]
    assert svg_response.text.startswith('<svg') and '72 paired M5 scenarios' in svg_response.text
    assert client.post("/api/v1/research", headers=_header(writer)).status_code == 405
    for name in ("simulation-manifest.json", "policy-results.csv", "policy-daily.csv", "policy-comparison.svg", "source-evaluations.json"):
        (tmp_path / name).write_bytes((research.EVIDENCE / name).read_bytes())
    (tmp_path / "policy-results.csv").write_text("tampered")
    monkeypatch.setattr(research, "EVIDENCE", tmp_path)
    assert client.get("/api/v1/research", headers=_header(reader)).status_code == 503
