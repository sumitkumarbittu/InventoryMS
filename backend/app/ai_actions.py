"""Provider-independent, disabled-by-default AI action contracts.

The live API exposes capability metadata only. This module has no database
write tool, SQL interpreter, outbound provider client, or order executor.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
import re
import secrets
import threading
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal, Protocol

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from backend.app.auth import Principal, require_reader

ActionKind = Literal["read", "write"]
ContextKind = Literal["predictive", "research", "replenishment"]


@dataclass(frozen=True)
class ActionSpec:
    action_id: str
    kind: ActionKind
    context: ContextKind
    required_role: Literal["reader", "writer"]
    timeout_ms: int
    max_cost_cents: int
    permitted_fields: tuple[str, ...]


ACTION_REGISTRY: dict[str, ActionSpec] = {
    "explain_forecast": ActionSpec("explain_forecast", "read", "predictive", "reader", 3000, 0,
                                   ("series_id", "source_sha256", "forecast_units", "risk_score")),
    "review_replenishment_draft": ActionSpec("review_replenishment_draft", "write", "replenishment", "writer", 3000, 0,
                                              ("series_id", "source_sha256", "forecast_units", "risk_score")),
}


class ForecastFacts(BaseModel):
    model_config = ConfigDict(extra="forbid")

    series_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_:.-]+$")
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    forecast_units: float = Field(ge=0, allow_inf_nan=False)
    risk_score: float | None = Field(default=None, ge=0, le=100, allow_inf_nan=False)


class NumericClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact: Literal["forecast_units", "risk_score"]
    value: float = Field(allow_inf_nan=False)
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class ProviderAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    narrative: str = Field(min_length=1, max_length=600)
    claims: list[NumericClaim] = Field(default_factory=list, max_length=8)
    cost_cents: int = Field(ge=0)

    @model_validator(mode="after")
    def prohibit_unattributed_numbers(self) -> ProviderAnswer:
        if re.search(r"\d", self.narrative):
            raise ValueError("Narrative may not contain unstructured numeric claims")
        return self


class Provider(Protocol):
    async def generate(self, action_id: str, facts: ForecastFacts) -> object: ...


class AuditSink(Protocol):
    def record(self, actor: str, action_id: str, outcome: str) -> None: ...


class ActionUnavailable(RuntimeError):
    pass


class ActionDenied(RuntimeError):
    pass


class ActionGateway:
    """Constrain future providers to read-only, typed, attributable outputs."""

    def __init__(self, provider: Provider | None, enabled: frozenset[str], audit: AuditSink):
        self.provider = provider
        self.enabled = enabled
        self.audit = audit

    async def explain(self, actor: Principal, action_id: str, context: ContextKind,
                      raw_facts: Mapping[str, Any]) -> ProviderAnswer:
        spec = ACTION_REGISTRY.get(action_id)
        if spec is None or spec.context != context or spec.kind != "read":
            raise ActionDenied("Unknown or non-read action")
        if actor.role not in {"reader", "writer"}:
            raise ActionDenied("Reader permission required")
        if action_id not in self.enabled or self.provider is None:
            self.audit.record(actor.subject, action_id, "unavailable")
            raise ActionUnavailable("AI provider is not configured")
        try:
            facts = ForecastFacts.model_validate(dict(raw_facts))
            if not facts.model_fields_set <= set(spec.permitted_fields):
                raise ValueError("Action requested fields outside its registered data scope")
            answer = ProviderAnswer.model_validate(await asyncio.wait_for(
                self.provider.generate(action_id, facts), timeout=spec.timeout_ms / 1000))
            if answer.cost_cents > spec.max_cost_cents:
                raise ValueError("Provider budget exceeded")
            for claim in answer.claims:
                value = getattr(facts, claim.fact)
                if value is None or claim.source_sha256 != facts.source_sha256 or not math.isclose(claim.value, value, rel_tol=0, abs_tol=1e-9):
                    raise ValueError("Numeric claim lacks verified provenance")
        except (TimeoutError, ValidationError, ValueError) as exc:
            self.audit.record(actor.subject, action_id, "rejected")
            raise ActionUnavailable("AI response failed validation") from exc
        except Exception as exc:
            self.audit.record(actor.subject, action_id, "provider_failure")
            raise ActionUnavailable("AI provider unavailable") from exc
        self.audit.record(actor.subject, action_id, "read_completed")
        return answer


def canonical_payload(payload: Mapping[str, Any]) -> bytes:
    try:
        encoded = json.dumps(dict(payload), sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ActionDenied("Invalid approval payload") from exc
    return encoded.encode()


@dataclass
class PendingApproval:
    actor: str
    action_id: str
    payload_sha256: str
    resource_version: str
    expires_at: datetime
    nonce: str
    confirmed_by: str | None = None
    consumed: bool = False


class EphemeralApprovalLedger:
    """Reference lifecycle only; no live write action uses this process-local store.

    A durable transactional store is required before enabling write actions.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: dict[str, PendingApproval] = {}

    def propose(self, actor: Principal, action_id: str, payload: Mapping[str, Any],
                resource_version: str, *, now: datetime | None = None,
                ttl_seconds: int = 300) -> str:
        spec = ACTION_REGISTRY.get(action_id)
        if spec is None or spec.kind != "write" or actor.role != "writer":
            raise ActionDenied("Writer permission required for proposed action")
        if not resource_version or not 1 <= ttl_seconds <= 300:
            raise ActionDenied("Invalid approval lifetime or version")
        current = now or datetime.now(UTC)
        nonce = secrets.token_urlsafe(32)
        record = PendingApproval(actor.subject, action_id,
                                 hashlib.sha256(canonical_payload(payload)).hexdigest(),
                                 resource_version, current + timedelta(seconds=ttl_seconds), nonce)
        with self._lock:
            self._records[nonce] = record
        return nonce

    def confirm(self, actor: Principal, nonce: str, *, now: datetime | None = None) -> None:
        current = now or datetime.now(UTC)
        with self._lock:
            record = self._records.get(nonce)
            if record is None or record.consumed or record.expires_at <= current or actor.role != "writer" or actor.subject != record.actor:
                raise ActionDenied("Approval cannot be confirmed")
            record.confirmed_by = actor.subject

    def consume(self, actor: Principal, action_id: str, payload: Mapping[str, Any],
                resource_version: str, nonce: str, *, now: datetime | None = None) -> None:
        current = now or datetime.now(UTC)
        digest = hashlib.sha256(canonical_payload(payload)).hexdigest()
        with self._lock:
            record = self._records.get(nonce)
            if (record is None or record.consumed or record.expires_at <= current or
                    record.confirmed_by != actor.subject or actor.role != "writer" or
                    record.actor != actor.subject or record.action_id != action_id or
                    record.payload_sha256 != digest or record.resource_version != resource_version):
                raise ActionDenied("Approval is invalid, stale or already used")
            record.consumed = True


router = APIRouter(prefix="/api/v1/ai", dependencies=[Depends(require_reader)])


@router.get("/capabilities")
def capabilities(context: Annotated[ContextKind, Query()],
                 principal: Annotated[Principal, Depends(require_reader)]) -> dict[str, object]:
    """Expose only role-eligible slots; every provider is disabled in this build."""
    actions = [{"action_id": spec.action_id, "kind": spec.kind, "context": spec.context,
                "available": False, "reason": "provider_not_configured"}
               for spec in ACTION_REGISTRY.values()
               if spec.context == context and (spec.required_role == "reader" or principal.role == "writer")]
    return {"success": True, "data": {"context": context, "provider_state": "disabled", "actions": actions}}


@router.get("/health")
def provider_health(_principal: Annotated[Principal, Depends(require_reader)]) -> dict[str, object]:
    return {"success": True, "data": {"provider_state": "disabled", "external_requests": 0,
                                        "write_actions_enabled": False}}
