"""Accountable operational stockout-risk episodes, without automatic orders."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import Engine, text

from backend.app.audit import record_change
from backend.app.auth import Principal, require_reader, require_writer
from backend.app.deps import get_engine

router = APIRouter(prefix="/api/v1/alerts", dependencies=[Depends(require_reader)])
Database = Annotated[Engine, Depends(get_engine)]
Reader = Annotated[Principal, Depends(require_reader)]
Writer = Annotated[Principal, Depends(require_writer)]


class EvaluateRequest(BaseModel):
    product_id: int = Field(gt=0)
    warehouse_id: int = Field(gt=0)


class TransitionRequest(BaseModel):
    expected_version: int = Field(gt=0)


def alert_row(row: Any) -> dict[str, Any]:
    return {key: value for key, value in dict(row).items()}


@router.get("")
def list_alerts(engine: Database, _principal: Reader,
                state: Annotated[Literal["open", "acknowledged", "resolved"] | None, Query()] = None,
                limit: Annotated[int, Query(ge=1, le=100)] = 50,
                offset: Annotated[int, Query(ge=0, le=100000)] = 0) -> dict[str, Any]:
    with engine.connect() as connection:
        state_clause = "WHERE a.status = :state" if state else ""
        rows = connection.execute(text(f"""
            SELECT a.alert_id, a.product_id, p.name AS product_name,
                   a.warehouse_id, w.name AS warehouse_name, a.source, a.status,
                   a.available_stock, a.predicted_seven_day_demand,
                   a.observed_sales_days, a.version, a.created_at, a.updated_at,
                   creator.subject AS created_by, acknowledger.subject AS acknowledged_by,
                   a.acknowledged_at, resolver.subject AS resolved_by, a.resolved_at
            FROM ims.predictive_alerts a
            JOIN ims.products p USING (product_id)
            JOIN ims.warehouses w USING (warehouse_id)
            JOIN ims.app_users creator ON creator.user_id = a.created_by
            LEFT JOIN ims.app_users acknowledger ON acknowledger.user_id = a.acknowledged_by
            LEFT JOIN ims.app_users resolver ON resolver.user_id = a.resolved_by
            {state_clause}
            ORDER BY a.created_at DESC, a.alert_id DESC
            LIMIT :limit OFFSET :offset
        """), {"state": state, "limit": limit, "offset": offset}).mappings().all()
    return {"success": True, "data": {"items": [alert_row(row) for row in rows],
                                        "limit": limit, "offset": offset}}


@router.post("/evaluate")
def evaluate_alert(body: EvaluateRequest, engine: Database, actor: Writer) -> dict[str, Any]:
    if actor.user_id is None:
        raise HTTPException(403, "Individual user identity required")
    with engine.begin() as connection:
        snapshot = connection.execute(text("""
            SELECT s.available_stock,
                   COALESCE(sum(h.quantity_sold), 0) sold_units,
                   count(DISTINCT h.sale_date) observed_sales_days
            FROM ims.stock_levels s
            LEFT JOIN ims.sales_history h
              ON h.product_id = s.product_id AND h.warehouse_id = s.warehouse_id
             AND h.sale_date BETWEEN current_date - 29 AND current_date
            WHERE s.product_id = :product_id AND s.warehouse_id = :warehouse_id
            GROUP BY s.available_stock
        """), body.model_dump()).mappings().first()
        if snapshot is None:
            raise HTTPException(404, "Stock location not found")
        days = int(snapshot["observed_sales_days"])
        if days < 7:
            return {"success": True, "data": {"state": "insufficient_history", "observed_sales_days": days}}
        forecast = round(float(snapshot["sold_units"]) / 30 * 7, 3)
        if forecast <= float(snapshot["available_stock"]) or forecast <= 0:
            return {"success": True, "data": {"state": "no_risk", "observed_sales_days": days,
                                               "predicted_seven_day_demand": forecast}}
        inserted = connection.execute(text("""
            INSERT INTO ims.predictive_alerts
                (product_id, warehouse_id, available_stock, predicted_seven_day_demand,
                 observed_sales_days, created_by)
            VALUES (:product_id, :warehouse_id, :available_stock, :forecast, :days, :user_id)
            ON CONFLICT (product_id, warehouse_id)
              WHERE status IN ('open', 'acknowledged') DO NOTHING
            RETURNING alert_id, status, version
        """), {**body.model_dump(), "available_stock": snapshot["available_stock"],
               "forecast": forecast, "days": days, "user_id": actor.user_id}).mappings().first()
        if inserted is not None:
            record_change(connection, actor, "predictive_alert.open", inserted["alert_id"])
            return {"success": True, "data": {"state": "created", **alert_row(inserted)}}
        active = connection.execute(text("""
            SELECT alert_id, status, version FROM ims.predictive_alerts
            WHERE product_id = :product_id AND warehouse_id = :warehouse_id
              AND status IN ('open', 'acknowledged')
        """), body.model_dump()).mappings().one()
        return {"success": True, "data": {"state": "existing", **alert_row(active)}}


def transition(engine: Engine, actor: Principal, alert_id: int, expected_version: int,
               action: Literal["acknowledge", "resolve"]) -> dict[str, Any]:
    if actor.user_id is None:
        raise HTTPException(403, "Individual user identity required")
    if action == "acknowledge":
        previous, target = "open", "acknowledged"
        actor_column, time_column = "acknowledged_by", "acknowledged_at"
    else:
        previous, target = "acknowledged", "resolved"
        actor_column, time_column = "resolved_by", "resolved_at"
    # Column names come exclusively from the fixed mapping above, never input.
    with engine.begin() as connection:
        row = connection.execute(text(f"""
            UPDATE ims.predictive_alerts SET status = :target, version = version + 1,
                   {actor_column} = :user_id, {time_column} = now(), updated_at = now()
            WHERE alert_id = :alert_id AND status = :previous AND version = :expected_version
            RETURNING alert_id, status, version
        """), {"target": target, "user_id": actor.user_id, "alert_id": alert_id,
               "previous": previous, "expected_version": expected_version}).mappings().first()
        if row is None:
            exists = connection.execute(text("SELECT 1 FROM ims.predictive_alerts WHERE alert_id = :id"),
                                        {"id": alert_id}).scalar()
            raise HTTPException(409 if exists else 404, "Alert state or version changed" if exists else "Alert not found")
        record_change(connection, actor, f"predictive_alert.{action}", alert_id)
        return {"success": True, "data": alert_row(row)}


@router.post("/{alert_id}/acknowledge")
def acknowledge_alert(alert_id: int, body: TransitionRequest, engine: Database,
                      actor: Writer) -> dict[str, Any]:
    return transition(engine, actor, alert_id, body.expected_version, "acknowledge")


@router.post("/{alert_id}/resolve")
def resolve_alert(alert_id: int, body: TransitionRequest, engine: Database,
                  actor: Writer) -> dict[str, Any]:
    return transition(engine, actor, alert_id, body.expected_version, "resolve")
