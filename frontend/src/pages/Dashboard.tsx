import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { apiGet } from '../api/client'
import type { DashboardData } from '../api/client'
import { helpFor } from '../context-help'
import { useAuth } from '../auth-context'

type UnitDashboard = Omit<DashboardData, 'top_products'> & {
  top_products: (DashboardData['top_products'][number] & { total_quantity_sold: number })[]
}

const numberFormat = new Intl.NumberFormat()

function formatInventoryValue(value: string | number) {
  const match = /^([A-Z]{3}) (-?\d+(?:\.\d+)?)$/.exec(String(value))
  return match
    ? new Intl.NumberFormat(undefined, { style: 'currency', currency: match[1] }).format(Number(match[2]))
    : value
}

export function Dashboard() {
  const { session } = useAuth()
  const report = useQuery({
    queryKey: ['dashboard', session],
    queryFn: ({ signal }) => apiGet<UnitDashboard>('/api/v1/analytics/dashboard?overview_only=true', signal),
  })
  const data = report.data
  const maxUnits = Math.max(...(data?.top_products ?? []).map(row => Number(row.total_quantity_sold)), 1)
  return <>
    <div className="page-heading"><div><h1>Overview</h1><p className="muted">Dexter Manufacturing stock, sales, and replenishment priorities.</p></div>
      <Link className="button button-outline" to="/products">View products</Link></div>
    {report.isPending && <div className="panel loading-panel" role="status">Loading inventory overview…</div>}
    {report.isError && <div className="panel error-panel" role="alert"><h2>Overview unavailable</h2>
      <p>{report.error.message}</p><button className="button button-outline" type="button"
        onClick={() => void report.refetch()}>Try again</button></div>}
    {data && <>
      <section className="metrics-grid" aria-label="Inventory summary">
        {[
          ['Inventory at cost', formatInventoryValue(data.summary_metrics.total_inventory_value),
            data.summary_metrics.total_inventory_value === 'Unavailable'
              ? 'Requires recorded costs in one currency' : 'Based on recorded unit costs'],
          ['Products', numberFormat.format(data.summary_metrics.total_products), 'In the catalog'],
          ['Low-stock locations', numberFormat.format(data.summary_metrics.low_stock_count), 'Product and warehouse pairs at or below reorder point'],
          ['Critical warehouses', numberFormat.format(data.summary_metrics.critical_warehouses), 'Above 90% capacity'],
        ].map(([label, value, note]) => <article className="metric-card" key={label} data-help={helpFor(String(label))} tabIndex={0}>
          <span>{label}</span><strong>{value}</strong><small>{note}</small></article>)}</section>
      <nav className="dashboard-shortcuts" aria-label="Decision workflows">
        <Link to="/predictive">Explore demand</Link>
        <Link to="/stockouts">Review stockout alerts</Link>
        <Link to="/replenishment">Review reorder suggestions</Link>
      </nav>
      <div className="dashboard-grid">
        <section className="panel chart-panel" aria-labelledby="top-products-heading">
          <div className="panel-heading"><div><h2 id="top-products-heading">Top products by units</h2></div><span>Last 6 months</span></div>
          {data.top_products.length === 0 ? <div className="empty-state"><strong>No sales in the last six months</strong>
            <p>Product performance appears here after sales records are available.</p>
            <Link to="/orders">View orders</Link></div>
            : <ol className="bar-list">{data.top_products.slice(0, 5).map(item => {
              return <li key={item.product_id}><div className="bar-label">
                <Link data-help="Opens the catalog record for this product." to={`/products?record=${item.product_id}`}>{item.product_name}</Link><strong>{numberFormat.format(item.total_quantity_sold)} units</strong></div>
                <div className="bar-track" aria-hidden="true"><span style={{ width: `${Math.max(Number(item.total_quantity_sold) / maxUnits * 100, 2)}%` }} /></div>
              </li>
            })}</ol>}
        </section>
        <section className="panel alert-panel" aria-labelledby="low-stock-heading">
          <div className="panel-heading"><div><h2 id="low-stock-heading">Low stock</h2></div><Link to="/products">Products</Link></div>
          {data.low_stock_alerts.length === 0 ? <div className="empty-state"><strong>No low stock alerts</strong>
            <p>Products at or below their reorder point appear here.</p>
            <Link to="/products">Review products</Link></div>
            : <ul className="alert-list">{data.low_stock_alerts.slice(0, 5).map(item =>
              <li key={`${item.product_id}-${item.warehouse_name}`}><div><Link className="dashboard-product" data-help="Opens this product so you can check its details and stock at other warehouses." to={`/products?record=${item.product_id}`}>{item.name}</Link>
                <small>{item.warehouse_name}</small></div><span className="stock-pill">{item.current_stock === 0 ? 'Out of stock' : `${numberFormat.format(item.current_stock)} left`}</span></li>)}</ul>}
        </section>
      </div>
    </>}
  </>
}
