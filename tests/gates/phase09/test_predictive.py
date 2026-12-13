"""Authenticated predictive artifact contract and source-integrity checks."""

import json

from fastapi.testclient import TestClient
from sqlalchemy import Engine

from backend.app import predictive
from tests.gates.phase03.test_operations import client, engine  # noqa: F401
from tests.gates.phase05.test_identity import _header, _issue


def test_reader_research_contract_and_export(client: TestClient, engine: Engine):  # noqa: F811
    reader = _issue(engine, "research-reader", "reader")
    assert client.get("/api/v1/predictive").status_code == 401
    response = client.get("/api/v1/predictive", headers=_header(reader))
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["scope"] == "local_research" and len(data["items"]) == 24
    assert data["observed_source"] == "m5" and data["stock_source"] == "synthetic_phase06"
    assert len(data["suppliers"]) == 5
    assert all(item["on_time_rate"] is None for item in data["suppliers"])
    assert all(item["stock_source"] == "synthetic_phase06" for item in data["items"])
    expected_method = json.loads((predictive.G07 / "experiment-manifest.json").read_text())["selected_method"]
    assert data["model"]["selected_method"] == expected_method
    chosen = data["items"][0]["series_id"]
    detail = client.get(f"/api/v1/predictive/series/{chosen}", headers=_header(reader))
    assert detail.status_code == 200 and len(detail.json()["data"]["days"]) == 28
    detail_data = detail.json()["data"]
    assert detail_data["classification"]["abc_class"] is None
    assert detail_data["classification"]["demand_pattern"] in {"stable", "variable", "intermittent", "no_observed_demand"}
    assert detail_data["days"][-1]["projected_balance_without_orders"] <= detail_data["simulated_initial_on_hand"]
    assert client.get("/api/v1/predictive/series/not-a-series", headers=_header(reader)).status_code == 404
    exported = client.get("/api/v1/predictive/decisions.csv", headers=_header(reader))
    assert exported.status_code == 200 and exported.text.count("\n") == 25
    assert "synthetic_phase06" in exported.text and "customer_name" not in exported.text
    assert client.post("/api/v1/predictive", headers=_header(reader)).status_code == 405


def test_corrupt_forecast_evidence_fails_closed(client: TestClient, engine: Engine, monkeypatch, tmp_path):  # noqa: F811
    reader = _issue(engine, "research-reader-corrupt", "reader")
    (tmp_path / "forecast-results.csv").write_text("broken")
    (tmp_path / "experiment-manifest.json").write_text((predictive.G07 / "experiment-manifest.json").read_text())
    monkeypatch.setattr(predictive, "G07", tmp_path)
    response = client.get("/api/v1/predictive", headers=_header(reader))
    assert response.status_code == 503
    assert "checksum" not in response.text.lower()


def test_corrupt_decision_evidence_fails_closed(client: TestClient, engine: Engine, monkeypatch, tmp_path):  # noqa: F811
    reader = _issue(engine, "research-reader-decision", "reader")
    (tmp_path / "decision-sample.csv").write_text("broken")
    monkeypatch.setattr(predictive, "G08", tmp_path)
    assert client.get("/api/v1/predictive", headers=_header(reader)).status_code == 503
