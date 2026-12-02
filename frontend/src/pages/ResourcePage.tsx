import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { apiGet } from '../api/client'
import type { ApiPath } from '../api/generated'
import { useAuth } from '../auth-context'

type Resource = 'products' | 'warehouses' | 'vendors' | 'orders' | 'shipments'
type Row = Record<string, unknown>
type Column = { key: string, label: string }
type Config = { title: string, description: string, path: ApiPath, columns: Column[] }

const resources: Record<Resource, Config> = {
  products: { title: 'Products', description: 'Catalog and stock by warehouse.', path: '/api/v1/products', columns: [
    { key: 'name', label: 'Product' }, { key: 'sku', label: 'SKU' },
    { key: 'category', label: 'Category' }, { key: 'unit_price', label: 'Unit price' },
    { key: 'stock_by_warehouse', label: 'Stock by warehouse' },
  ] },
  warehouses: { title: 'Warehouses', description: 'Capacity and utilization across locations.', path: '/api/v1/warehouses', columns: [
    { key: 'name', label: 'Warehouse' }, { key: 'location', label: 'Location' },
    { key: 'capacity', label: 'Capacity' }, { key: 'current_utilization', label: 'Used' },
    { key: 'utilization_percentage', label: 'Utilization %' },
  ] },
  vendors: { title: 'Suppliers', description: 'Supplier contacts and catalog coverage.', path: '/api/v1/vendors', columns: [
    { key: 'name', label: 'Supplier' }, { key: 'email', label: 'Email' },
    { key: 'phone', label: 'Phone' }, { key: 'product_count', label: 'Products' },
  ] },
  orders: { title: 'Orders', description: 'Purchase and sales orders.', path: '/api/v1/orders', columns: [
    { key: 'order_id', label: 'Order' }, { key: 'order_type', label: 'Type' },
    { key: 'vendor_name', label: 'Supplier' }, { key: 'status', label: 'Status' },
    { key: 'total_amount', label: 'Total' },
  ] },
  shipments: { title: 'Shipments', description: 'Inbound and outbound movement.', path: '/api/v1/shipments', columns: [
    { key: 'shipment_id', label: 'Shipment' }, { key: 'type', label: 'Type' },
    { key: 'warehouse_name', label: 'Warehouse' }, { key: 'status', label: 'Status' },
    { key: 'item_count', label: 'Items' },
  ] },
}

function cell(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—'
  return String(value)
}

export function ResourcePage({ resource }: { resource: Resource }) {
  const { token, session } = useAuth()
  const [search, setSearch] = useState('')
  const config = resources[resource]
  const query = useQuery({
    queryKey: [resource, session],
    queryFn: ({ signal }) => apiGet<Row[]>(config.path, token ?? '', signal),
  })
  const filtered = useMemo(() => {
    const term = search.trim().toLocaleLowerCase()
    if (!term) return query.data ?? []
    return (query.data ?? []).filter(row => config.columns.slice(0, 3).some(column =>
      cell(row[column.key]).toLocaleLowerCase().includes(term)))
  }, [query.data, search, config])

  return <>
    <div className="page-heading"><div><p className="eyebrow">Operations</p>
      <h1>{config.title}</h1><p className="muted">{config.description}</p></div></div>
    <section className="panel resource-panel" aria-labelledby="resource-heading">
      <div className="resource-toolbar"><div><h2 id="resource-heading">All {config.title.toLowerCase()}</h2>
        <p className="muted">{query.data ? `${query.data.length} records` : 'Live records'}</p></div>
        <label className="search-field"><span className="sr-only">Search {config.title.toLowerCase()}</span>
          <span aria-hidden="true">⌕</span><input type="search" placeholder={`Search ${config.title.toLowerCase()}`}
            value={search} onChange={event => setSearch(event.target.value)} /></label></div>
      {query.isPending && <p className="table-state" role="status">Loading {config.title.toLowerCase()}…</p>}
      {query.isError && <div className="table-state" role="alert">
        <p>{query.error.message}</p><button className="button button-outline" type="button"
          onClick={() => void query.refetch()}>Try again</button></div>}
      {query.data && filtered.length === 0 && <p className="table-state">
        {search ? 'No matching records. Try another search.' : `No ${config.title.toLowerCase()} yet.`}
      </p>}
      {filtered.length > 0 && <div className="table-scroll"><table>
        <caption className="sr-only">{config.title} from the inventory API</caption>
        <thead><tr>{config.columns.map(column =>
          <th key={column.key} scope="col">{column.label}</th>)}</tr></thead>
        <tbody>{filtered.map((row, index) => <tr key={String(row[`${resource.slice(0, -1)}_id`] ?? index)}>
          {config.columns.map(column => <td key={column.key}>{cell(row[column.key])}</td>)}</tr>)}</tbody>
      </table></div>}
    </section>
  </>
}
