"""Enforce owner-approved G12 numerical targets against measured results."""

import json
from pathlib import Path

import pytest

RESULTS = json.loads((Path(__file__).resolve().parents[3] /
                      "engineering/evidence/phase-12/benchmark-results.json").read_text())


@pytest.mark.parametrize("environment,measure", [
    ("local", "api_read"), ("local", "api_write"), ("local", "api_search"),
    ("local", "sql_read"), ("local", "dashboard_cold"),
    ("local", "navigation"), ("local", "browser_search"),
    ("local", "forecast_inference"),
    ("supabase", "api_read"), ("supabase", "api_write"),
    ("supabase", "api_search"), ("supabase", "sql_read"),
])
def test_measured_p95_meets_approved_target(environment: str, measure: str) -> None:
    record = RESULTS[environment][measure]
    minimum = 100 if environment == "supabase" else 30
    assert record["samples"] >= minimum, f"{environment} {measure} lacks enough samples"
    assert record["p95_ms"] is not None, f"{environment} {measure} remains unmeasured"
    assert record["p95_ms"] <= record["target_ms"], (
        f"{environment} {measure}: {record['p95_ms']} ms > {record['target_ms']} ms"
    )


def test_concurrency_memory_and_cloud_storage_budgets() -> None:
    assert RESULTS["local"]["concurrent_users"] >= 10
    assert RESULTS["local"]["concurrent_requests"] >= 1000
    assert RESULTS["local"]["unexpected_api_error_rate"] < 0.01
    assert RESULTS["local"]["peak_ml_rss_bytes"] < 4 * 1024**3
    assert RESULTS["supabase"]["database_bytes"] < 400 * 1024**2
    assert RESULTS["supabase"]["persistent_vendor_rows_before"] == (
        RESULTS["supabase"]["persistent_vendor_rows_after"]
    )
    cloud = RESULTS["supabase"]
    assert cloud["concurrent_users"] >= 10
    assert cloud["concurrent_requests"] >= 1000
    assert cloud["concurrent_unexpected_error_rate"] < 0.01
    assert cloud["session_pooler"]["cleanup_verified"] is True
    for operation in ("read", "search", "write", "concurrent"):
        result = cloud["session_pooler"][operation]
        assert result["samples"] >= (1000 if operation == "concurrent" else 100)
        assert 0 < result["p50_ms"] <= result["p95_ms"] <= result["p99_ms"] <= result["max_ms"]
        assert result["throughput_rps"] > 0
        assert result["unexpected_errors"] == 0
