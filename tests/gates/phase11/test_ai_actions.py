"""Typed provider boundary, disabled runtime, approval binding and replay defense."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from backend.app.ai_actions import (
    ACTION_REGISTRY,
    ActionDenied,
    ActionGateway,
    ActionUnavailable,
    EphemeralApprovalLedger,
)
from backend.app.auth import Principal
from tests.gates.phase03.test_operations import client, engine  # noqa: F401
from tests.gates.phase05.test_identity import _header, _issue

READER = Principal(1, "ai-reader", "reader")
WRITER = Principal(2, "ai-writer", "writer")
FACTS = {"series_id": "FOODS_1_160_WI_3_evaluation", "source_sha256": "a" * 64,
         "forecast_units": 28.5, "risk_score": 42.0}


class Audit:
    def __init__(self):
        self.events = []

    def record(self, actor: str, action_id: str, outcome: str) -> None:
        self.events.append((actor, action_id, outcome))


class Provider:
    def __init__(self, answer):
        self.answer = answer
        self.received = None

    async def generate(self, action_id, facts):
        self.received = (action_id, facts)
        return self.answer


def answer(**changes):
    return {"narrative": "Demand remains variable.", "claims": [
        {"fact": "forecast_units", "value": 28.5, "source_sha256": "a" * 64}],
        "cost_cents": 0, **changes}


def test_disabled_provider_and_role_restrictions():
    audit = Audit()
    gateway = ActionGateway(None, frozenset(), audit)
    with pytest.raises(ActionUnavailable):
        asyncio.run(gateway.explain(READER, "explain_forecast", "predictive", FACTS))
    with pytest.raises(ActionDenied):
        asyncio.run(gateway.explain(READER, "review_replenishment_draft", "replenishment", FACTS))
    with pytest.raises(ActionDenied):
        asyncio.run(gateway.explain(READER, "explain_forecast", "research", FACTS))
    assert audit.events == [("ai-reader", "explain_forecast", "unavailable")]


def test_typed_provider_output_and_cost_are_enforced():
    audit = Audit()
    provider = Provider(answer())
    gateway = ActionGateway(provider, frozenset({"explain_forecast"}), audit)
    result = asyncio.run(gateway.explain(READER, "explain_forecast", "predictive", FACTS))
    assert result.claims[0].value == 28.5
    assert provider.received[1].model_dump() == FACTS
    assert audit.events[-1] == ("ai-reader", "explain_forecast", "read_completed")
    for invalid in (
        answer(claims=[{"fact": "forecast_units", "value": 99, "source_sha256": "a" * 64}]),
        answer(claims=[{"fact": "forecast_units", "value": 28.5, "source_sha256": "b" * 64}]),
        answer(narrative="Place 100 orders now."),
        answer(cost_cents=1),
        {"narrative": "A", "claims": [], "cost_cents": 0, "secret": "unexpected"},
    ):
        gateway.provider = Provider(invalid)
        with pytest.raises(ActionUnavailable):
            asyncio.run(gateway.explain(READER, "explain_forecast", "predictive", FACTS))
    with pytest.raises(ActionUnavailable):
        asyncio.run(gateway.explain(READER, "explain_forecast", "predictive", {**FACTS, "token": "hidden"}))
    with pytest.raises(ActionUnavailable):
        asyncio.run(gateway.explain(READER, "explain_forecast", "predictive",
                                    {**FACTS, "series_id": "A; DROP TABLE ims.products"}))
    assert all("hidden" not in str(event) for event in audit.events)


def test_provider_failure_and_timeout_are_redacted(monkeypatch):
    class Broken:
        async def generate(self, _action_id, _facts):
            raise RuntimeError("private provider credential")

    class Slow:
        async def generate(self, _action_id, _facts):
            await asyncio.sleep(0.1)
            return answer()

    audit = Audit()
    gateway = ActionGateway(Broken(), frozenset({"explain_forecast"}), audit)
    with pytest.raises(ActionUnavailable, match="provider unavailable") as failed:
        asyncio.run(gateway.explain(READER, "explain_forecast", "predictive", FACTS))
    assert "credential" not in str(failed.value)
    original = ACTION_REGISTRY["explain_forecast"]
    monkeypatch.setitem(ACTION_REGISTRY, "explain_forecast", replace(original, timeout_ms=1))
    gateway.provider = Slow()
    with pytest.raises(ActionUnavailable, match="failed validation"):
        asyncio.run(gateway.explain(READER, "explain_forecast", "predictive", FACTS))
    assert audit.events == [("ai-reader", "explain_forecast", "provider_failure"),
                            ("ai-reader", "explain_forecast", "rejected")]


def test_write_approval_binds_actor_payload_version_expiry_and_nonce():
    ledger = EphemeralApprovalLedger()
    now = datetime(2026, 12, 6, tzinfo=UTC)
    payload = {"series_id": "A", "quantity": 5}
    with pytest.raises(ActionDenied):
        ledger.propose(READER, "review_replenishment_draft", payload, "v1", now=now)
    nonce = ledger.propose(WRITER, "review_replenishment_draft", payload, "v1", now=now, ttl_seconds=30)
    with pytest.raises(ActionDenied):
        ledger.consume(WRITER, "review_replenishment_draft", payload, "v1", nonce, now=now)
    with pytest.raises(ActionDenied):
        ledger.confirm(READER, nonce, now=now)
    ledger.confirm(WRITER, nonce, now=now)
    for actor, changed, version, candidate in (
        (READER, payload, "v1", nonce),
        (Principal(3, "other-writer", "writer"), payload, "v1", nonce),
        (WRITER, {"series_id": "A", "quantity": 6}, "v1", nonce),
        (WRITER, payload, "v2", nonce),
        (WRITER, payload, "v1", "forged"),
    ):
        with pytest.raises(ActionDenied):
            ledger.consume(actor, "review_replenishment_draft", changed, version, candidate, now=now)
    ledger.consume(WRITER, "review_replenishment_draft", payload, "v1", nonce, now=now)
    with pytest.raises(ActionDenied):
        ledger.consume(WRITER, "review_replenishment_draft", payload, "v1", nonce, now=now)
    expired = ledger.propose(WRITER, "review_replenishment_draft", payload, "v1", now=now, ttl_seconds=1)
    with pytest.raises(ActionDenied):
        ledger.confirm(WRITER, expired, now=now + timedelta(seconds=1))


def test_approval_consumption_is_atomic_under_concurrency():
    ledger = EphemeralApprovalLedger()
    payload = {"series_id": "A", "quantity": 5}
    nonce = ledger.propose(WRITER, "review_replenishment_draft", payload, "v1")
    ledger.confirm(WRITER, nonce)

    def attempt():
        try:
            ledger.consume(WRITER, "review_replenishment_draft", payload, "v1", nonce)
            return True
        except ActionDenied:
            return False

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sum(pool.map(lambda _index: attempt(), range(8))) == 1


def test_live_api_is_read_only_and_never_exposes_provider_or_credentials(client: TestClient, engine: Engine):  # noqa: F811
    reader = _issue(engine, "ai-capability-reader", "reader")
    writer = _issue(engine, "ai-capability-writer", "writer")
    assert client.get("/api/v1/ai/capabilities?context=predictive").status_code == 401
    read = client.get("/api/v1/ai/capabilities?context=predictive", headers=_header(reader))
    assert read.status_code == 200
    assert read.json()["data"]["actions"] == [{"action_id": "explain_forecast", "kind": "read",
        "context": "predictive", "available": False, "reason": "provider_not_configured"}]
    denied = client.get("/api/v1/ai/capabilities?context=replenishment", headers=_header(reader))
    allowed = client.get("/api/v1/ai/capabilities?context=replenishment", headers=_header(writer))
    assert denied.json()["data"]["actions"] == []
    assert allowed.json()["data"]["actions"][0]["available"] is False
    assert client.get("/api/v1/ai/capabilities?context=inventory", headers=_header(reader)).status_code == 422
    assert client.post("/api/v1/ai/capabilities?context=predictive", headers=_header(writer)).status_code == 405
    assert client.post("/api/v1/ai/actions/explain_forecast", headers=_header(writer)).status_code == 404
    health = client.get("/api/v1/ai/health", headers=_header(reader))
    assert health.json()["data"] == {"provider_state": "disabled", "external_requests": 0,
                                      "write_actions_enabled": False}
    assert reader not in str(read.json()) and writer not in str(read.json())
