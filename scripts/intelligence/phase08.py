"""Explainable, non-executing inventory decisions and local alert lifecycle."""

from __future__ import annotations

import math
import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from statistics import mean, pstdev


@dataclass(frozen=True)
class Incoming:
    arrival: date
    units: int


@dataclass(frozen=True)
class Stock:
    on_hand: int
    reserved: int
    unaccounted_backorders: int
    incoming: tuple[Incoming, ...] = ()

    def __post_init__(self) -> None:
        if min(self.on_hand, self.reserved, self.unaccounted_backorders) < 0 or self.reserved > self.on_hand:
            raise ValueError("Invalid stock or reservation balance")
        if any(item.units < 0 for item in self.incoming):
            raise ValueError("Incoming quantity must be nonnegative")


@dataclass(frozen=True)
class Forecast:
    source: str
    series_id: str
    generated_on: date
    starts_on: date
    daily_units: tuple[float, ...]
    error_std: float | None

    def __post_init__(self) -> None:
        if not self.source or not self.series_id or any(not math.isfinite(value) or value < 0 for value in self.daily_units):
            raise ValueError("Forecast needs a source identity and nonnegative finite demand")
        if self.error_std is not None and (not math.isfinite(self.error_std) or self.error_std < 0):
            raise ValueError("Invalid uncertainty scale")


def inventory_position(stock: Stock, *, as_of: date, through: date) -> int:
    """Backorders here exclude already reserved units by contract."""
    arrivals = sum(item.units for item in stock.incoming if as_of <= item.arrival <= through)
    return stock.on_hand - stock.reserved - stock.unaccounted_backorders + arrivals


def decide(stock: Stock, forecast: Forecast | None, *, as_of: date, lead_days: int,
           review_days: int = 7, service_z: float = 1.65, max_age_days: int = 30,
           max_order_units: int | None = None) -> dict[str, object]:
    if lead_days < 1 or review_days < 0 or not math.isfinite(service_z) or service_z < 0:
        raise ValueError("Invalid lead time, review period or service factor")
    if max_order_units is not None and max_order_units < 0:
        raise ValueError("Invalid order cap")
    if forecast is None:
        return {"status": "unavailable", "reason": "missing_forecast", "order_units": 0}
    if forecast.generated_on > as_of or (as_of - forecast.generated_on).days > max_age_days:
        return {"status": "unavailable", "reason": "stale_or_future_forecast", "order_units": 0}
    offset = (as_of - forecast.starts_on).days
    horizon = lead_days + review_days
    if offset < 0 or offset + horizon > len(forecast.daily_units) or forecast.error_std is None:
        return {"status": "unavailable", "reason": "missing_horizon_or_uncertainty", "order_units": 0}
    demand = forecast.daily_units[offset:offset + horizon]
    lead_demand = sum(demand[:lead_days])
    safety = service_z * forecast.error_std * math.sqrt(lead_days)
    reorder_point = math.ceil(lead_demand + safety)
    arrival_limit = as_of + timedelta(days=lead_days)
    position = inventory_position(stock, as_of=as_of, through=arrival_limit)
    target = math.ceil(sum(demand) + safety)
    suggested = max(0, target - position) if position <= reorder_point else 0
    quantity = min(suggested, max_order_units) if max_order_units is not None else suggested
    start_available = stock.on_hand - stock.reserved - stock.unaccounted_backorders
    projected = float(start_available)
    minimum = projected
    for day, units in enumerate(demand[:lead_days], start=1):
        day_date = as_of + timedelta(days=day)
        projected += sum(item.units for item in stock.incoming if item.arrival == day_date)
        projected -= units
        minimum = min(minimum, projected)
    deficit = max(0.0, -minimum)
    risk_score = round(min(100.0, 100 * deficit / max(1.0, lead_demand + safety)), 2)
    reasons = []
    if position <= reorder_point:
        reasons.append("position_at_or_below_reorder_point")
    if deficit > 0:
        reasons.append("projected_shortfall_before_replenishment")
    if max_order_units is not None and quantity < suggested:
        reasons.append("order_cap_applied")
    return {"status": "ready", "source": forecast.source, "series_id": forecast.series_id,
            "inventory_position": position, "lead_time_demand": round(lead_demand, 3),
            "safety_stock": round(safety, 3), "reorder_point": reorder_point,
            "target_units": target, "order_units": quantity, "unbounded_order_units": suggested,
            "order_by": as_of.isoformat(), "expected_arrival": arrival_limit.isoformat(),
            "risk_score": risk_score, "risk_kind": "heuristic_not_probability",
            "projected_minimum_before_arrival": round(minimum, 3), "reasons": reasons,
            "automatically_ordered": False}


def supplier_delivery_reliability(deliveries: list[tuple[date, date]]) -> dict[str, object]:
    if not deliveries:
        return {"sample_count": 0, "on_time_rate": None, "mean_delay_days": None}
    delays = [(actual - expected).days for expected, actual in deliveries]
    return {"sample_count": len(delays), "on_time_rate": sum(day <= 0 for day in delays) / len(delays),
            "mean_delay_days": mean(delays)}


def abc_classes(usage_value: dict[str, float]) -> dict[str, str]:
    if any(not math.isfinite(value) or value < 0 for value in usage_value.values()):
        raise ValueError("Usage value must be finite and nonnegative")
    total = sum(usage_value.values())
    if not total:
        return {key: "unclassified" for key in usage_value}
    result = {}
    running = 0.0
    for key, value in sorted(usage_value.items(), key=lambda pair: (-pair[1], pair[0])):
        before = running / total
        result[key] = "A" if before < 0.8 else "B" if before < 0.95 else "C"
        running += value
    return result


def demand_pattern(history: list[float]) -> str:
    if not history or any(not math.isfinite(value) or value < 0 for value in history):
        return "unknown"
    if all(value == 0 for value in history):
        return "no_observed_demand"
    nonzero = [value for value in history if value > 0]
    if len(nonzero) / len(history) < 0.5:
        return "intermittent"
    return "variable" if pstdev(history) / mean(history) > 1 else "stable"


class AlertStore:
    """Transactional research alert ledger. Never points at production PostgreSQL."""

    def __init__(self, path: Path):
        self.path = path
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS alerts (
                alert_key TEXT PRIMARY KEY, source TEXT NOT NULL, series_id TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('open','acknowledged','resolved')),
                risk_score REAL NOT NULL, actor TEXT NOT NULL, updated_at TEXT NOT NULL)""")

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, isolation_level="IMMEDIATE", timeout=5)

    def upsert(self, key: str, *, source: str, series_id: str, risk_score: float, actor: str) -> None:
        if not all((key, source, series_id, actor)) or not 0 <= risk_score <= 100:
            raise ValueError("Invalid alert identity or score")
        with self._connect() as db:
            existing = db.execute("SELECT source, series_id FROM alerts WHERE alert_key=?", (key,)).fetchone()
            if existing is not None and existing != (source, series_id):
                raise ValueError("Alert key belongs to another source or series")
            db.execute("""INSERT INTO alerts VALUES (?, ?, ?, 'open', ?, ?, datetime('now'))
                ON CONFLICT(alert_key) DO UPDATE SET risk_score=excluded.risk_score,
                actor=excluded.actor, updated_at=excluded.updated_at
                WHERE alerts.status != 'resolved'""",
                       (key, source, series_id, risk_score, actor))

    def transition(self, key: str, *, from_status: str, to_status: str, actor: str) -> bool:
        if (from_status, to_status) not in {("open", "acknowledged"), ("open", "resolved"), ("acknowledged", "resolved")} or not actor:
            raise ValueError("Invalid alert transition")
        with self._connect() as db:
            cursor = db.execute("""UPDATE alerts SET status=?, actor=?, updated_at=datetime('now')
                WHERE alert_key=? AND status=?""", (to_status, actor, key, from_status))
            return cursor.rowcount == 1

    def get(self, key: str) -> dict[str, object] | None:
        with self._connect() as db:
            row = db.execute("SELECT alert_key, source, series_id, status, risk_score, actor FROM alerts WHERE alert_key=?", (key,)).fetchone()
        return dict(zip(("alert_key", "source", "series_id", "status", "risk_score", "actor"), row)) if row else None
