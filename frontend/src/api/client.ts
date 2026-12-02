import type { ApiPath, HealthResponse } from './generated'

export type ProductRow = {
  product_id: number
  name: string
  sku: string | null
  category: string | null
  unit_price: string | number
  stock_by_warehouse: string | null
}

export type VendorRow = {
  vendor_id: number
  name: string
  email: string | null
  phone: string | null
  product_count: number
}

export type WarehouseRow = {
  warehouse_id: number
  name: string
  location: string
  capacity: number
  current_utilization: number
  utilization_percentage: string | number
}

export type OrderRow = {
  order_id: number
  order_type: string
  vendor_name: string
  order_date: string
  status: string
  total_amount: string | number
}

export type ShipmentRow = {
  shipment_id: number
  type: string
  warehouse_name: string
  status: string
  shipment_date: string | null
  item_count: number
}

export type DashboardData = {
  summary_metrics: {
    total_inventory_value: string | number
    low_stock_count: number
    total_products: number
    critical_warehouses: number
    avg_warehouse_utilization: string | number
  }
  low_stock_alerts: Array<{
    product_id: number
    name: string
    warehouse_name: string
    current_stock: number
    reorder_point: number
    alert_level: string
  }>
  top_products: Array<{
    product_id: number
    product_name: string
    total_revenue: string | number
  }>
}

export class ApiError extends Error {
  readonly status: number
  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

export async function apiRequest<T>(path: string, token: string, method: 'GET' | 'POST' | 'PUT' | 'DELETE',
  body?: unknown, signal?: AbortSignal, fullResponse = false): Promise<T> {
  if (!path.startsWith('/api/v1/')) throw new ApiError('Invalid API path.', 0)
  let response: Response
  try {
    response = await fetch(path, {
      method,
      signal,
      headers: { Accept: 'application/json', Authorization: `Bearer ${token}`,
        ...(body === undefined ? {} : { 'Content-Type': 'application/json' }) },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    })
  } catch {
    throw new ApiError('Cannot reach the API. Check the backend service.', 0)
  }

  let payload: unknown
  try {
    payload = await response.json()
  } catch {
    throw new ApiError('The API returned an unreadable response.', response.status)
  }
  if (!response.ok) {
    const message = isRecord(payload) && typeof payload.error === 'string'
      ? payload.error
      : 'The request failed.'
    throw new ApiError(message, response.status)
  }
  if (!isRecord(payload) || payload.success !== true || (method === 'GET' && !('data' in payload))) {
    throw new ApiError('The API response did not match its contract.', response.status)
  }
  return (fullResponse ? payload : payload.data) as T
}

export function apiGet<T>(path: ApiPath | string, token: string, signal?: AbortSignal): Promise<T> {
  return apiRequest<T>(path, token, 'GET', undefined, signal)
}

export function apiGetEnvelope<T>(path: string, token: string, signal?: AbortSignal): Promise<T> {
  return apiRequest<T>(path, token, 'GET', undefined, signal, true)
}

export async function apiHealth(signal?: AbortSignal): Promise<boolean> {
  try {
    const response = await fetch('/api/v1/health', { signal })
    const payload: HealthResponse = await response.json()
    return response.ok && payload.service === 'inventory-api' && payload.status === 'ok'
  } catch {
    return false
  }
}
