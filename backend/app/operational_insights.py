"""Observed supplier delivery reliability and value-based ABC classification."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import Engine, text

from backend.app.auth import Principal, require_reader
from backend.app.deps import get_engine

router = APIRouter(prefix="/api/v1/insights", dependencies=[Depends(require_reader)])
Database = Annotated[Engine, Depends(get_engine)]
Months = Annotated[int, Query(ge=1, le=60)]


def classify_abc(values: list[tuple[int, Decimal]], a_cutoff: Decimal = Decimal("0.80"),
                 b_cutoff: Decimal = Decimal("0.95")) -> dict[int, str | None]:
    """Rank comparable values; the item crossing a threshold stays in that class."""
    if not Decimal(0) < a_cutoff < b_cutoff < Decimal(1):
        raise ValueError("ABC thresholds must satisfy 0 < A < B < 1")
    if any(value < 0 for _, value in values) or len({key for key, _ in values}) != len(values):
        raise ValueError("Invalid product values")
    total = sum((value for _, value in values), Decimal(0))
    if total <= 0:
        return {key: None for key, _ in values}
    ordered = sorted(values, key=lambda item: (-item[1], item[0]))
    cumulative = Decimal(0)
    result: dict[int, str | None] = {}
    for key, value in ordered:
        if value == 0:
            result[key] = "C"
            continue
        share_before = cumulative / total
        result[key] = "A" if share_before < Decimal("0.80") else "B" if share_before < Decimal("0.95") else "C"
        cumulative += value
    return result


def supplier_reliability(engine: Engine, months: int) -> list[dict[str, Any]]:
    with engine.connect() as connection:
        suppliers = connection.execute(text("SELECT vendor_id, name FROM ims.vendors ORDER BY vendor_id")).mappings().all()
        deliveries = connection.execute(text("""
            SELECT vendor_id, shipment_id, shipment_date, expected_delivery, actual_delivery
            FROM ims.shipments
            WHERE type = 'inbound' AND status = 'delivered' AND vendor_id IS NOT NULL
              AND shipment_date >= current_date - make_interval(months => :months)
            ORDER BY vendor_id, shipment_id
        """), {"months": months}).mappings().all()
    by_supplier: dict[int, list[Any]] = defaultdict(list)
    for row in deliveries:
        by_supplier[row["vendor_id"]].append(row)
    output = []
    for supplier in suppliers:
        rows = by_supplier[supplier["vendor_id"]]
        eligible = [row for row in rows if isinstance(row["expected_delivery"], date)
                    and isinstance(row["actual_delivery"], date)
                    and isinstance(row["shipment_date"], date)
                    and row["expected_delivery"] >= row["shipment_date"]
                    and row["actual_delivery"] >= row["shipment_date"]]
        on_time = sum(row["actual_delivery"] <= row["expected_delivery"] for row in eligible)
        lead_days = [(row["actual_delivery"] - row["shipment_date"]).days for row in eligible]
        output.append({"supplier_id": supplier["vendor_id"], "supplier_name": supplier["name"],
                       "source": "ims.inbound_delivered_shipments", "observed_count": len(eligible),
                       "incomplete_count": len(rows) - len(eligible), "on_time_count": on_time,
                       "on_time_rate": round(on_time / len(eligible), 6) if eligible else None,
                       "mean_actual_lead_days": round(sum(lead_days) / len(lead_days), 3) if lead_days else None,
                       "status": "observed" if eligible else "unavailable"})
    return output


def abc_classification(engine: Engine, months: int, a_cutoff: Decimal = Decimal("0.80"),
                       b_cutoff: Decimal = Decimal("0.95")) -> dict[str, Any]:
    if not Decimal(0) < a_cutoff < b_cutoff < Decimal(1):
        raise ValueError("ABC thresholds must satisfy 0 < A < B < 1")
    with engine.connect() as connection:
        products = connection.execute(text("""
            SELECT product_id, name, sku, unit_cost, cost_currency
            FROM ims.products
            ORDER BY product_id
        """)).mappings().all()
        sales = connection.execute(text("""
            SELECT product_id, sale_currency, count(*) observation_count,
                   sum(quantity_sold) units_sold, sum(total_revenue) revenue_amount
            FROM ims.sales_history
            WHERE sale_date >= current_date - make_interval(months => :months)
            GROUP BY product_id, sale_currency
        """), {"months": months}).mappings().all()
    by_product: dict[int, list[Any]] = defaultdict(list)
    for row in sales:
        by_product[row["product_id"]].append(row)
    items: list[dict[str, Any]] = []
    groups: dict[tuple[str, str], list[tuple[int, Decimal]]] = defaultdict(list)
    for product in products:
        records = by_product[product["product_id"]]
        count = sum(int(row["observation_count"]) for row in records)
        units = sum(int(row["units_sold"]) for row in records)
        revenue = sum((Decimal(row["revenue_amount"]) for row in records), Decimal(0))
        cost = product["unit_cost"]
        cost_currency = product["cost_currency"]
        currencies = {row["sale_currency"] for row in records}
        basis: str | None = None
        currency: str | None = None
        value: Decimal | None = None
        reason: str | None = None
        if not records:
            reason = "no_sales_history"
        elif cost is not None and cost_currency is not None:
            basis = "annual_consumption_cost"
            currency = cost_currency
            value = Decimal(units) * Decimal(12) / Decimal(months) * Decimal(cost)
        elif len(currencies) == 1 and None not in currencies:
            basis = "annualized_sales_revenue_proxy"
            currency = next(iter(currencies))
            value = revenue * Decimal(12) / Decimal(months)
        else:
            reason = "missing_cost_or_currency" if None in currencies else "mixed_sales_currencies"
        item = {"product_id": product["product_id"], "name": product["name"],
                "sku": product["sku"], "observation_count": count, "units_sold": units,
                "revenue": str(revenue) if len(currencies) == 1 and None not in currencies else None,
                "value": str(value) if value is not None else None, "valuation_basis": basis,
                "currency": currency, "reason": reason, "abc_class": None}
        items.append(item)
        if basis and currency and value is not None:
            groups[(basis, currency)].append((product["product_id"], value))
    results = []
    for (basis, currency), values in sorted(groups.items()):
        classes = classify_abc(values, a_cutoff, b_cutoff)
        for item in items:
            if item["product_id"] in classes:
                item["abc_class"] = classes[item["product_id"]]
        results.append({"valuation_basis": basis, "currency": currency,
                        "total_annual_value": str(sum((value for _, value in values), Decimal(0))),
                        "classified_count": sum(value > 0 for _, value in values)})
    return {"source": "ims.products.unit_cost; ims.sales_history", "months": months,
            "thresholds": {"A": str(a_cutoff), "B": str(b_cutoff), "C": "1"},
            "returns_policy": "sales_history has no return marker; returns are not netted",
            "status": "classified" if results else "unavailable", "groups": results, "items": items}


@router.get("/supplier-reliability")
def supplier_reliability_route(engine: Database, _principal: Annotated[Principal, Depends(require_reader)],
                               months: Months = 12) -> dict[str, Any]:
    return {"success": True, "data": {"months": months, "suppliers": supplier_reliability(engine, months)}}


@router.get("/abc")
def abc_route(engine: Database, _principal: Annotated[Principal, Depends(require_reader)],
              months: Months = 12, a_cutoff: Annotated[Decimal, Query(gt=0, lt=1)] = Decimal("0.80"),
              b_cutoff: Annotated[Decimal, Query(gt=0, lt=1)] = Decimal("0.95")) -> dict[str, Any]:
    try:
        result = abc_classification(engine, months, a_cutoff, b_cutoff)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"success": True, "data": result}
