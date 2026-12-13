"""Forecast routes with reproducible monthly baselines and validation."""

import calendar
import math
from datetime import date
from itertools import pairwise
from statistics import mean, pvariance
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError

from backend.app.audit import record_change
from backend.app.auth import Principal, require_reader, require_writer
from backend.app.deps import get_engine
from backend.app.schemas import ForecastEvaluation, ForecastMethod, ForecastRequest

router = APIRouter(prefix="/api/v1/forecast", dependencies=[Depends(require_reader)])
Database = Annotated[Engine, Depends(get_engine)]
Writer = Annotated[Principal, Depends(require_writer)]


def _month_shift(start: date, delta: int) -> date:
    index = start.year * 12 + start.month - 1 + delta
    return date(index // 12, index % 12 + 1, 1)


def _history(
    engine: Engine, product_id: int, warehouse_id: int, months: int
) -> list[int]:
    with engine.connect() as connection:
        rows = connection.execute(
            text("""
            SELECT date_trunc('month', sale_date)::date sales_month,
                   sum(quantity_sold)::integer total_quantity
            FROM ims.sales_history
            WHERE product_id = :product_id AND warehouse_id = :warehouse_id
              AND sale_date >= current_date - make_interval(months => :months)
            GROUP BY date_trunc('month', sale_date)::date
            ORDER BY sales_month
        """),
            {"product_id": product_id, "warehouse_id": warehouse_id, "months": months},
        ).all()
    return [int(row[1]) for row in rows]


def _predict(
    data: list[int], periods: int, method: ForecastMethod
) -> tuple[list[float], float]:
    if method == "ensemble":
        parts = [
            _predict(data, periods, name)
            for name in (
                "moving_average",
                "exponential_smoothing",
                "trend_analysis",
                "seasonal",
            )
        ]
        usable = [(values, confidence) for values, confidence in parts if values]
        if not usable:
            return [], 0
        weight = sum(max(confidence, 1) for _, confidence in usable)
        result = [
            sum(
                values[i] * max(confidence, 1) / weight for values, confidence in usable
            )
            for i in range(periods)
        ]
        return result, mean(confidence for _, confidence in usable)
    if method == "moving_average":
        if len(data) < 3:
            return [], 0
        recent = data[-3:]
        value = mean(recent)
        confidence = max(0.0, min(100.0, 100 - pvariance(recent) / max(value, 1) * 50))
        return [float(value)] * periods, confidence
    if method == "exponential_smoothing":
        if len(data) < 2:
            return [], 0
        value = float(data[0])
        for actual in data[1:]:
            value = 0.3 * actual + 0.7 * value
        recent = data[-min(6, len(data)) :]
        trend = mean(b - a for a, b in pairwise(recent))
        confidence = max(0.0, min(100.0, (1 - abs(trend) / max(mean(recent), 1)) * 100))
        return [value] * periods, confidence
    if method == "trend_analysis":
        if len(data) < 3:
            return [], 0
        xbar = (len(data) - 1) / 2
        ybar = mean(data)
        denominator = sum((i - xbar) ** 2 for i in range(len(data)))
        slope = (
            sum((i - xbar) * (value - ybar) for i, value in enumerate(data))
            / denominator
        )
        intercept = ybar - slope * xbar
        residual = sum(
            (value - slope * i - intercept) ** 2 for i, value in enumerate(data)
        )
        total = sum((value - ybar) ** 2 for value in data)
        confidence = max(0.0, min(100.0, (1 - residual / total) * 100)) if total else 0
        return [
            max(0.0, slope * (len(data) + i) + intercept) for i in range(periods)
        ], confidence
    if method == "seasonal":
        if len(data) < 24:
            return [], 0
        pattern = [mean(data[i::12]) for i in range(12)]
        center = mean(pattern)
        confidence = max(
            0.0, min(100.0, 100 - math.sqrt(pvariance(pattern)) / max(center, 1) * 100)
        )
        return [
            float(pattern[(len(data) + i) % 12]) for i in range(periods)
        ], confidence
    raise ValueError("Unsupported forecast method")


@router.post("/generate")
def generate_forecast(
    body: ForecastRequest, engine: Database, _role: Writer
) -> dict[str, Any]:
    history = _history(engine, body.product_id, body.warehouse_id, 24)
    values, confidence = _predict(history, body.periods, body.method)
    if not values:
        raise HTTPException(422, "Insufficient sales history for forecasting")
    start = date.today().replace(day=1)
    records = []
    try:
        with engine.begin() as connection:
            for index, value in enumerate(values):
                period_start = _month_shift(start, index)
                period_end = date(
                    period_start.year,
                    period_start.month,
                    calendar.monthrange(period_start.year, period_start.month)[1],
                )
                record = {
                    "product_id": body.product_id,
                    "warehouse_id": body.warehouse_id,
                    "period_start": period_start,
                    "period_end": period_end,
                    "predicted_demand": max(0, round(value)),
                    "forecast_method": body.method,
                    "confidence_level": round(confidence, 2),
                }
                connection.execute(
                    text("""
                    INSERT INTO ims.forecasting_data
                        (product_id, warehouse_id, period_start, period_end,
                         predicted_demand, forecast_method, confidence_level)
                    VALUES (:product_id, :warehouse_id, :period_start, :period_end,
                            :predicted_demand, :forecast_method, :confidence_level)
                """),
                    record,
                )
                records.append(record)
            record_change(connection, _role, "forecast.generate", body.product_id)
    except IntegrityError as exc:
        raise HTTPException(
            409, "Forecast references an unknown product or warehouse"
        ) from exc
    return {
        "success": True,
        "data": records,
        "message": "Forecast generated successfully",
    }


@router.post("/evaluate")
def evaluate_forecast(body: ForecastEvaluation, engine: Database) -> dict[str, Any]:
    history = _history(engine, body.product_id, body.warehouse_id, 36)
    if len(history) < 15:
        raise HTTPException(422, "At least 15 monthly observations are required")
    actual = history[-12:]
    predicted, _ = _predict(history[:-12], 12, body.method)
    if not predicted:
        raise HTTPException(422, "Insufficient training history for this method")
    errors = [abs(a - p) for a, p in zip(actual, predicted)]
    mae = mean(errors)
    mse = mean(error**2 for error in errors)
    nonzero = [abs(a - p) / a * 100 for a, p in zip(actual, predicted) if a]
    mape = mean(nonzero) if nonzero else 0
    metrics = {
        "mae": round(mae, 2),
        "mse": round(mse, 2),
        "rmse": round(math.sqrt(mse), 2),
        "mape": round(mape, 2),
        "accuracy_score": round(max(0, 100 - mape), 2),
    }
    return {"success": True, "data": metrics, "message": "Evaluation completed"}
