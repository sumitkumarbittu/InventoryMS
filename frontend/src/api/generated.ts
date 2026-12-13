// Generated from engineering/evidence/phase-03/openapi.json. Do not edit by hand.

export interface EvaluateRequest {
  "product_id": number
  "warehouse_id": number
}

export interface ForecastEvaluation {
  "method"?: "moving_average" | "exponential_smoothing" | "trend_analysis" | "seasonal" | "ensemble"
  "product_id": number
  "warehouse_id": number
}

export interface ForecastRequest {
  "method"?: "moving_average" | "exponential_smoothing" | "trend_analysis" | "seasonal" | "ensemble"
  "periods"?: number
  "product_id": number
  "warehouse_id": number
}

export interface HTTPValidationError {
  "detail"?: Array<ValidationError>
}

export interface HealthResponse {
  "database"?: "not_checked"
  "service"?: "inventory-api"
  "status"?: "ok"
}

export interface OrderCreate {
  "items"?: Array<OrderItemCreate>
  "order": OrderFields
}

export interface OrderFields {
  "customer_name"?: string | null
  "expected_delivery"?: string | null
  "notes"?: string | null
  "order_date": string
  "order_type": "purchase" | "sale"
  "payment_status"?: "pending" | "partial" | "paid"
  "payment_terms"?: string | null
  "status"?: "pending" | "confirmed" | "shipped" | "delivered" | "cancelled"
  "total_amount"?: number | string | null
  "vendor_id"?: number | null
}

export interface OrderItemCreate {
  "product_id": number
  "quantity": number
  "unit_price": number | string
}

export interface ProductCreate {
  "category"?: string | null
  "description"?: string | null
  "expiry_days"?: number | null
  "is_perishable"?: boolean
  "name": string
  "reorder_point"?: number
  "sku"?: string | null
  "unit_of_measure"?: string
  "unit_price": number | string
  "vendor_id"?: number | null
}

export interface ProductUpdate {
  "category"?: string | null
  "description"?: string | null
  "expiry_days"?: number | null
  "is_perishable"?: boolean | null
  "name"?: string | null
  "reorder_point"?: number | null
  "sku"?: string | null
  "unit_of_measure"?: string | null
  "unit_price"?: number | string | null
  "vendor_id"?: number | null
}

export interface ShipmentCreate {
  "items"?: Array<ShipmentItemCreate>
  "shipment": ShipmentFields
}

export interface ShipmentFields {
  "actual_delivery"?: string | null
  "carrier"?: string | null
  "customer_name"?: string | null
  "expected_delivery"?: string | null
  "notes"?: string | null
  "shipment_date"?: string | null
  "status"?: "pending" | "in_transit" | "delivered" | "cancelled"
  "tracking_number"?: string | null
  "type": "inbound" | "outbound"
  "vendor_id"?: number | null
  "warehouse_id": number
}

export interface ShipmentItemCreate {
  "product_id": number
  "quantity": number
  "unit_price"?: number | string | null
}

export interface StockChange {
  "operation"?: "add" | "subtract"
  "quantity": number
  "reason"?: string
  "warehouse_id": number
}

export interface TransitionRequest {
  "expected_version": number
}

export interface ValidationError {
  "ctx"?: unknown
  "input"?: unknown
  "loc": Array<string | number>
  "msg": string
  "type": string
}

export interface VendorCreate {
  "address"?: string | null
  "contact_person"?: string | null
  "email"?: string | null
  "name": string
  "payment_terms"?: string | null
  "phone"?: string | null
  "product_categories"?: string | null
  "rating"?: number | string
}

export interface VendorUpdate {
  "address"?: string | null
  "contact_person"?: string | null
  "email"?: string | null
  "name"?: string | null
  "payment_terms"?: string | null
  "phone"?: string | null
  "product_categories"?: string | null
  "rating"?: number | string | null
}

export interface WarehouseCreate {
  "address"?: string | null
  "capacity": number
  "location": string
  "manager_contact"?: string | null
  "manager_name"?: string | null
  "name": string
}

export interface WarehouseUpdate {
  "address"?: string | null
  "capacity"?: number | null
  "location"?: string | null
  "manager_contact"?: string | null
  "manager_name"?: string | null
  "name"?: string | null
}

export type ApiPath = "/api/v1/ai/capabilities" |
  "/api/v1/ai/health" |
  "/api/v1/alerts" |
  "/api/v1/alerts/evaluate" |
  "/api/v1/alerts/{alert_id}/acknowledge" |
  "/api/v1/alerts/{alert_id}/resolve" |
  "/api/v1/analytics/dashboard" |
  "/api/v1/analytics/demand-supply" |
  "/api/v1/analytics/inventory-turnover" |
  "/api/v1/analytics/low-stock" |
  "/api/v1/analytics/sales-trends" |
  "/api/v1/analytics/top-products" |
  "/api/v1/analytics/vendor-performance" |
  "/api/v1/analytics/warehouse-utilization" |
  "/api/v1/datasets" |
  "/api/v1/datasets/{source}/export.csv" |
  "/api/v1/forecast/evaluate" |
  "/api/v1/forecast/generate" |
  "/api/v1/health" |
  "/api/v1/insights/abc" |
  "/api/v1/insights/supplier-reliability" |
  "/api/v1/logout" |
  "/api/v1/orders" |
  "/api/v1/orders/{order_id}" |
  "/api/v1/predictive" |
  "/api/v1/predictive/decisions.csv" |
  "/api/v1/predictive/series/{series_id}" |
  "/api/v1/products" |
  "/api/v1/products/{product_id}" |
  "/api/v1/products/{product_id}/stock" |
  "/api/v1/ready" |
  "/api/v1/research" |
  "/api/v1/research/report.csv" |
  "/api/v1/research/report.json" |
  "/api/v1/research/report.svg" |
  "/api/v1/research/scenario/{origin}/{series_id}" |
  "/api/v1/session" |
  "/api/v1/shipments" |
  "/api/v1/shipments/{shipment_id}" |
  "/api/v1/vendors" |
  "/api/v1/vendors/{vendor_id}" |
  "/api/v1/warehouses" |
  "/api/v1/warehouses/{warehouse_id}"
