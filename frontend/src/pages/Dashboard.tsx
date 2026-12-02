import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { apiGet } from '../api/client'
import type { DashboardData } from '../api/client'
import { useAuth } from '../auth-context'

const money = (value: number | string) => new Intl.NumberFormat(undefined, {
  style: 'currency', currency: 'USD', maximumFractionDigits: 0,
}).format(Number(value))

export function Dashboard() {
  const { token, session } = useAuth()
  const report = useQuery({
    queryKey: ['dashboard', session],
    queryFn: ({ signal }) => apiGet<DashboardData>('/api/v1/analytics/dashboard', token ?? '', signal),
  })
  const data = report.data
  return <>
    <div className="page-heading"><div><p className="eyebrow">Live inventory</p>
      <h1>Overview</h1><p className="muted">A clear view of stock, value, and movement.</p></div>
      <Link className="button button-outline" to="/products">View products ↗</Link></div>
    {report.isPending && <div className="panel loading-panel" role="status">Loading inventory overview…</div>}
    {report.isError && <div className="panel error-panel" role="alert"><h2>Overview unavailable</h2>
      <p>{report.error.message}</p><button className="button button-outline" type="button"
        onClick={() => void report.refetch()}>Try again</button></div>}
    {data && <>
      <section className="metrics-grid" aria-label="Inventory summary">
        {[
          ['Total inventory value', money(data.summary_metrics.total_inventory_value), 'At current unit prices'],
          ['Products', data.summary_metrics.total_products, 'In the catalog'],
          ['Low stock', data.summary_metrics.low_stock_count, 'At or below reorder point'],
          ['Critical warehouses', data.summary_metrics.critical_warehouses, 'Above 90% capacity'],
        ].map(([label, value, note]) => <article className="metric-card" key={label}>
          <span>{label}</span><strong>{value}</strong><small>{note}</small></article>)}</section>
      <div className="dashboard-grid">
        <section className="panel chart-panel" aria-labelledby="top-products-heading">
          <div className="panel-heading"><div><p className="eyebrow">Sales</p>
            <h2 id="top-products-heading">Top products</h2></div><span>Last 6 months</span></div>
          {data.top_products.length === 0 ? <p className="empty-state">No sales history yet. Product performance will appear here.</p>
            : <ol className="bar-list">{data.top_products.slice(0, 5).map(item => {
              const max = Math.max(...data.top_products.map(row => Number(row.total_revenue)), 1)
              return <li key={item.product_id}><div className="bar-label">
                <span>{item.product_name}</span><strong>{money(item.total_revenue)}</strong></div>
                <div className="bar-track" aria-hidden="true"><span style={{ width: `${Math.max(Number(item.total_revenue) / max * 100, 2)}%` }} /></div>
              </li>
            })}</ol>}
        </section>
        <section className="panel alert-panel" aria-labelledby="low-stock-heading">
          <div className="panel-heading"><div><p className="eyebrow">Attention</p>
            <h2 id="low-stock-heading">Low stock</h2></div><Link to="/products">Products ↗</Link></div>
          {data.low_stock_alerts.length === 0 ? <p className="empty-state">No low stock alerts right now.</p>
            : <ul className="alert-list">{data.low_stock_alerts.slice(0, 5).map(item =>
              <li key={`${item.product_id}-${item.warehouse_name}`}><div><strong>{item.name}</strong>
                <small>{item.warehouse_name}</small></div><span className="stock-pill">{item.current_stock} left</span></li>)}</ul>}
        </section>
      </div>
    </>}
  </>
}
