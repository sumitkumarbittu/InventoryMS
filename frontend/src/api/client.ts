import type { ApiPath } from './generated'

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

export async function apiRequest<T>(path: string, method: 'GET' | 'POST' | 'PUT' | 'DELETE',
  body?: unknown, signal?: AbortSignal, fullResponse = false): Promise<T> {
  if (!path.startsWith('/api/v1/')) throw new ApiError('Invalid API path.', 0)
  let response: Response
  try {
    response = await fetch(path, {
      method,
      signal,
      headers: { Accept: 'application/json', 'X-IMS-Request': 'workspace',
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
    if (response.status === 401 && !['/api/v1/session', '/api/v1/login'].includes(path)) {
      window.dispatchEvent(new Event('ims-session-invalid'))
    }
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

export function apiGet<T>(path: ApiPath | string, signal?: AbortSignal): Promise<T> {
  return apiRequest<T>(path, 'GET', undefined, signal)
}

export function apiGetEnvelope<T>(path: string, signal?: AbortSignal): Promise<T> {
  return apiRequest<T>(path, 'GET', undefined, signal, true)
}

export type ApiReadiness = 'ready' | 'database-unavailable' | 'api-unavailable'

export async function apiReadiness(signal?: AbortSignal): Promise<ApiReadiness> {
  try {
    const response = await fetch('/api/v1/ready', { signal, cache: 'no-store' })
    const payload: unknown = await response.json()
    if (!isRecord(payload)) return 'api-unavailable'
    if (response.ok && payload.database === 'connected') return 'ready'
    if (response.status === 503 && typeof payload.error === 'string') return 'database-unavailable'
    return 'api-unavailable'
  } catch {
    return 'api-unavailable'
  }
}
