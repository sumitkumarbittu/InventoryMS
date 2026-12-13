"""Validated write contracts for inventory operations."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class VendorCreate(StrictModel):
    name: str = Field(min_length=1, max_length=255)
    contact_person: str | None = None
    email: str | None = None
    phone: str | None = None
    address: str | None = None
    rating: Decimal = Field(default=Decimal(0), ge=0, le=5)
    product_categories: str | None = None
    payment_terms: str | None = None


class VendorUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    contact_person: str | None = None
    email: str | None = None
    phone: str | None = None
    address: str | None = None
    rating: Decimal | None = Field(default=None, ge=0, le=5)
    product_categories: str | None = None
    payment_terms: str | None = None


class WarehouseCreate(StrictModel):
    name: str = Field(min_length=1, max_length=255)
    location: str = Field(min_length=1, max_length=255)
    capacity: int = Field(gt=0)
    address: str | None = None
    manager_name: str | None = None
    manager_contact: str | None = None


class WarehouseUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    location: str | None = Field(default=None, min_length=1, max_length=255)
    capacity: int | None = Field(default=None, gt=0)
    address: str | None = None
    manager_name: str | None = None
    manager_contact: str | None = None


class ProductCreate(StrictModel):
    name: str = Field(min_length=1, max_length=255)
    category: str | None = None
    description: str | None = None
    unit_price: Decimal = Field(ge=0)
    vendor_id: int | None = Field(default=None, gt=0)
    sku: str | None = None
    unit_of_measure: str = "pieces"
    reorder_point: int = Field(default=10, ge=0)
    is_perishable: bool = False
    expiry_days: int | None = Field(default=None, ge=0)


class ProductUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    category: str | None = None
    description: str | None = None
    unit_price: Decimal | None = Field(default=None, ge=0)
    vendor_id: int | None = Field(default=None, gt=0)
    sku: str | None = None
    unit_of_measure: str | None = None
    reorder_point: int | None = Field(default=None, ge=0)
    is_perishable: bool | None = None
    expiry_days: int | None = Field(default=None, ge=0)


class StockChange(StrictModel):
    warehouse_id: int = Field(gt=0)
    quantity: int = Field(gt=0)
    operation: Literal["add", "subtract"] = "add"
    reason: str = Field(default="manual adjustment", min_length=1, max_length=500)


class OrderItemCreate(StrictModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0)
    unit_price: Decimal = Field(ge=0)


class OrderFields(StrictModel):
    vendor_id: int | None = Field(default=None, gt=0)
    customer_name: str | None = Field(default=None, min_length=1, max_length=255)
    order_type: Literal["purchase", "sale"]
    order_date: date
    expected_delivery: date | None = None
    status: Literal["pending", "confirmed", "shipped", "delivered", "cancelled"] = (
        "pending"
    )
    payment_terms: str | None = None
    payment_status: Literal["pending", "partial", "paid"] = "pending"
    total_amount: Decimal | None = Field(default=None, ge=0)
    notes: str | None = None

    @model_validator(mode="after")
    def valid_counterparty(self) -> "OrderFields":
        if self.order_type == "purchase" and (self.vendor_id is None or self.customer_name is not None):
            raise ValueError("Purchase orders require a supplier and no customer name")
        if self.order_type == "sale" and (self.customer_name is None or not self.customer_name.strip() or self.vendor_id is not None):
            raise ValueError("Sales orders require a customer name and no supplier")
        return self


class OrderCreate(StrictModel):
    order: OrderFields
    items: list[OrderItemCreate] = Field(default_factory=list)


class ShipmentItemCreate(StrictModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0)
    unit_price: Decimal | None = Field(default=None, ge=0)


class ShipmentFields(StrictModel):
    type: Literal["inbound", "outbound"]
    warehouse_id: int = Field(
        gt=0, validation_alias=AliasChoices("warehouse_id", "warehouseId")
    )
    vendor_id: int | None = Field(default=None, gt=0)
    customer_name: str | None = None
    carrier: str | None = None
    tracking_number: str | None = None
    status: Literal["pending", "in_transit", "delivered", "cancelled"] = "pending"
    shipment_date: date | None = None
    expected_delivery: date | None = None
    actual_delivery: date | None = None
    notes: str | None = None


class ShipmentCreate(StrictModel):
    shipment: ShipmentFields
    items: list[ShipmentItemCreate] = Field(default_factory=list)


ForecastMethod = Literal[
    "moving_average", "exponential_smoothing", "trend_analysis", "seasonal", "ensemble"
]


class ForecastRequest(StrictModel):
    product_id: int = Field(gt=0)
    warehouse_id: int = Field(gt=0)
    periods: int = Field(default=12, ge=1, le=24)
    method: ForecastMethod = "ensemble"


class ForecastEvaluation(StrictModel):
    product_id: int = Field(gt=0)
    warehouse_id: int = Field(gt=0)
    method: ForecastMethod = "ensemble"
