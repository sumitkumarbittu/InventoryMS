import type { ApiPath } from '../api/generated'

export type Resource = 'products' | 'warehouses' | 'vendors' | 'orders' | 'shipments'
export type Row = Record<string, unknown>
export type Field = { key: string, label: string, kind?: 'number' | 'date' | 'select' | 'textarea',
  required?: boolean, options?: readonly string[], source?: 'vendors' | 'products' | 'warehouses' }
export type Config = { title: string, singular: string, description: string, path: ApiPath,
  id: string, columns: readonly Field[], fields: readonly Field[], create: boolean, edit: boolean,
  remove: boolean }

export const resources: Record<Resource, Config> = {
  products: {
    title: 'Products', singular: 'product', description: 'Catalog and stock by warehouse.',
    path: '/api/v1/products', id: 'product_id', create: true, edit: true, remove: false,
    columns: [{ key: 'name', label: 'Product' }, { key: 'sku', label: 'SKU' },
      { key: 'category', label: 'Category' }, { key: 'unit_price', label: 'Unit price' },
      { key: 'stock_by_warehouse', label: 'Stock by warehouse' }],
    fields: [{ key: 'name', label: 'Name', required: true }, { key: 'sku', label: 'SKU' },
      { key: 'category', label: 'Category' }, { key: 'unit_price', label: 'Unit price', kind: 'number', required: true },
      { key: 'reorder_point', label: 'Reorder point', kind: 'number' },
      { key: 'vendor_id', label: 'Supplier', kind: 'select', source: 'vendors' },
      { key: 'unit_of_measure', label: 'Unit of measure' },
      { key: 'description', label: 'Description', kind: 'textarea' }],
  },
  warehouses: {
    title: 'Warehouses', singular: 'warehouse', description: 'Capacity and utilization across locations.',
    path: '/api/v1/warehouses', id: 'warehouse_id', create: true, edit: true, remove: false,
    columns: [{ key: 'name', label: 'Warehouse' }, { key: 'location', label: 'Location' },
      { key: 'capacity', label: 'Capacity' }, { key: 'current_utilization', label: 'Used' },
      { key: 'utilization_percentage', label: 'Utilization %' }],
    fields: [{ key: 'name', label: 'Name', required: true },
      { key: 'location', label: 'Location', required: true },
      { key: 'capacity', label: 'Capacity', kind: 'number', required: true },
      { key: 'address', label: 'Address' }, { key: 'manager_name', label: 'Manager' },
      { key: 'manager_contact', label: 'Manager contact' }],
  },
  vendors: {
    title: 'Suppliers', singular: 'supplier', description: 'Supplier contacts and catalog coverage.',
    path: '/api/v1/vendors', id: 'vendor_id', create: true, edit: true, remove: true,
    columns: [{ key: 'name', label: 'Supplier' }, { key: 'email', label: 'Email' },
      { key: 'phone', label: 'Phone' }, { key: 'product_count', label: 'Products' }],
    fields: [{ key: 'name', label: 'Name', required: true }, { key: 'contact_person', label: 'Contact person' },
      { key: 'email', label: 'Email' }, { key: 'phone', label: 'Phone' },
      { key: 'address', label: 'Address', kind: 'textarea' },
      { key: 'rating', label: 'Rating (0 to 5)', kind: 'number' },
      { key: 'payment_terms', label: 'Payment terms' }],
  },
  orders: {
    title: 'Orders', singular: 'order', description: 'Purchase and sales orders.',
    path: '/api/v1/orders', id: 'order_id', create: true, edit: false, remove: false,
    columns: [{ key: 'order_id', label: 'Order' }, { key: 'order_type', label: 'Type' },
      { key: 'counterparty_name', label: 'Counterparty' }, { key: 'status', label: 'Status' },
      { key: 'total_amount', label: 'Total' }],
    fields: [{ key: 'vendor_id', label: 'Supplier', kind: 'select', source: 'vendors', required: true },
      { key: 'customer_name', label: 'Customer name', required: true },
      { key: 'order_type', label: 'Order type', kind: 'select', options: ['purchase', 'sale'], required: true },
      { key: 'order_date', label: 'Order date', kind: 'date', required: true },
      { key: 'expected_delivery', label: 'Expected delivery', kind: 'date' },
      { key: 'payment_terms', label: 'Payment terms' },
      { key: 'notes', label: 'Notes', kind: 'textarea' }],
  },
  shipments: {
    title: 'Shipments', singular: 'shipment', description: 'Inbound and outbound movement.',
    path: '/api/v1/shipments', id: 'shipment_id', create: true, edit: false, remove: false,
    columns: [{ key: 'shipment_id', label: 'Shipment' }, { key: 'type', label: 'Type' },
      { key: 'warehouse_name', label: 'Warehouse' }, { key: 'status', label: 'Status' },
      { key: 'item_count', label: 'Items' }],
    fields: [{ key: 'type', label: 'Movement', kind: 'select', options: ['inbound', 'outbound'], required: true },
      { key: 'warehouse_id', label: 'Warehouse', kind: 'select', source: 'warehouses', required: true },
      { key: 'vendor_id', label: 'Supplier', kind: 'select', source: 'vendors' },
      { key: 'customer_name', label: 'Customer' }, { key: 'carrier', label: 'Carrier' },
      { key: 'tracking_number', label: 'Tracking number' },
      { key: 'shipment_date', label: 'Shipment date', kind: 'date' },
      { key: 'expected_delivery', label: 'Expected delivery', kind: 'date' },
      { key: 'notes', label: 'Notes', kind: 'textarea' }],
  },
}

export function display(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—'
  return String(value)
}

export function displayField(key: string, value: unknown): string {
  if (key === 'stock_by_warehouse' && typeof value === 'string') {
    return value.split(';').join(' · ')
  }
  if ((key === 'created_at' || key === 'updated_at') && typeof value === 'string') {
    const date = new Date(value)
    if (!Number.isNaN(date.getTime())) return new Intl.DateTimeFormat(undefined, {
      dateStyle: 'medium', timeStyle: 'short',
    }).format(date)
  }
  return display(value)
}

export function fieldLabel(key: string): string {
  const labels: Record<string, string> = {
    vendor_id: 'Supplier ID', warehouse_id: 'Warehouse ID', product_id: 'Product ID',
    order_id: 'Order ID', shipment_id: 'Shipment ID',
  }
  return labels[key] ?? key.replaceAll('_', ' ')
}
