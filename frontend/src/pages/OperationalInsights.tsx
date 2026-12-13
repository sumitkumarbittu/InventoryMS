import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { apiGet, apiRequest } from '../api/client'
import { helpFor } from '../context-help'
import { useAuth } from '../auth-context'
import './OperationalInsights.css'

type Supplier = { supplier_id: number, supplier_name: string, observed_count: number,
  incomplete_count: number, on_time_count: number, on_time_rate: number | null,
  mean_actual_lead_days: number | null }
type ClassItem = { product_id: number, name: string, observation_count: number,
  units_sold: number, value: string | null, valuation_basis: string | null,
  currency: string | null, reason: string | null, abc_class: string | null }
type ValueGroup = { valuation_basis: string, currency: string, total_annual_value: string, classified_count: number }
type Alert = { alert_id: number, product_name: string, warehouse_name: string, status: string,
  available_stock: number, predicted_seven_day_demand: number, observed_sales_days: number,
  version: number, created_by: string }

export function OperationalInsights({ mode = 'all' }: { mode?: 'alerts' | 'insights' | 'all' }) {
  const alertsOnly = mode === 'alerts'
  const showAlerts = mode !== 'insights'
  const { role, session } = useAuth()
  const cache = useQueryClient()
  const [state, setState] = useState<'open' | 'acknowledged' | 'resolved'>('open')
  const [offset, setOffset] = useState(0)
  const [productId, setProductId] = useState('')
  const [warehouseId, setWarehouseId] = useState('')
  const [evaluation, setEvaluation] = useState<string | null>(null)
  const suppliers = useQuery({ queryKey: ['suppliers-reliability', session], enabled: !alertsOnly,
    queryFn: ({ signal }) => apiGet<{ suppliers: Supplier[] }>('/api/v1/insights/supplier-reliability', signal) })
  const abc = useQuery({ queryKey: ['abc', session], enabled: !alertsOnly,
    queryFn: ({ signal }) => apiGet<{ status: string, groups: ValueGroup[], items: ClassItem[] }>(
      '/api/v1/insights/abc', signal) })
  const alerts = useQuery({ queryKey: ['alerts', session, state, offset], enabled: showAlerts,
    queryFn: ({ signal }) => apiGet<{ items: Alert[] }>(`/api/v1/alerts?state=${state}&limit=25&offset=${offset}`, signal) })
  const catalog = useQuery({
    queryKey: ['stockout-products', session], enabled: role === 'writer',
    queryFn: ({ signal }) => apiGet<{ product_id: number, name: string }[]>('/api/v1/products?page_size=100', signal),
  })
  const warehouses = useQuery({
    queryKey: ['stockout-warehouses', session], enabled: role === 'writer',
    queryFn: ({ signal }) => apiGet<{ warehouse_id: number, name: string }[]>('/api/v1/warehouses?page_size=100', signal),
  })
  const transition = useMutation({ mutationFn: ({ item, action }: { item: Alert, action: 'acknowledge' | 'resolve' }) =>
    apiRequest(`/api/v1/alerts/${item.alert_id}/${action}`, 'POST', { expected_version: item.version }),
    onSuccess: () => void cache.invalidateQueries({ queryKey: ['alerts', session] }) })
  const evaluate = useMutation({ mutationFn: () => apiRequest<{ state: string, observed_sales_days: number }>(
    '/api/v1/alerts/evaluate', 'POST',
    { product_id: Number(productId), warehouse_id: Number(warehouseId) }),
    onSuccess: result => { setEvaluation(result.state === 'insufficient_history'
      ? `Insufficient history: ${result.observed_sales_days} distinct sale dates; at least seven required.`
      : result.state === 'no_risk' ? 'No seven-day stockout risk from recorded sales and current stock.'
        : result.state === 'existing' ? 'An active episode already exists.' : 'New episode recorded.');
      void cache.invalidateQueries({ queryKey: ['alerts', session] }) },
    onError: () => setEvaluation('Evaluation failed. Check that the product is stocked at this warehouse.') })
  return <>
    <div className="page-heading"><div><h1>{alertsOnly ? 'Stockout Alerts' : 'Supplier & ABC Insights'}</h1>
      <p className="muted">{alertsOnly ? 'Review stock locations with a risk of running out.' : 'See which suppliers deliver on time and which products carry the most value.'}</p></div>
      <Link to="/training" className="button button-outline" aria-label="How this works">? How it works</Link></div>
    {!alertsOnly && <div className="manager-insights">
    <section className="panel" aria-labelledby="supplier-heading"><div className="panel-heading"><div>
      <p className="eyebrow">Last 12 months</p><h2 id="supplier-heading">Supplier reliability</h2></div></div>
      <p className="muted">Compare suppliers by the deliveries that arrived on time.</p>
      {suppliers.isPending && <p role="status">Loading suppliers…</p>}
      {suppliers.isError && <p role="alert">Supplier reliability unavailable. <button type="button" onClick={() => void suppliers.refetch()}>Retry</button></p>}
      {suppliers.data && (suppliers.data.suppliers.length === 0 ? <p>No suppliers recorded. Add suppliers and delivered shipments to measure reliability.</p> :
        <><ul className="manager-summary">{suppliers.data.suppliers.map(row => <li key={row.supplier_id}>
          <span>{row.supplier_name}</span><strong>{row.on_time_rate === null ? 'No delivery history'
            : `${Math.round(row.on_time_rate * 100)}% on time`}</strong></li>)}</ul>
        <details className="optional-fields"><summary>View delivery details</summary>
        <div className="table-scroll" tabIndex={0} role="region" aria-label="Supplier reliability table"><table className="data-table"><thead><tr><th scope="col">Supplier</th><th scope="col">Eligible</th>
          <th scope="col">Incomplete</th><th scope="col">On time</th><th scope="col">On-time rate</th><th scope="col">Mean lead</th>
        </tr></thead><tbody>{suppliers.data.suppliers.map(row => <tr key={row.supplier_id}><th scope="row">{row.supplier_name}</th>
          <td>{row.observed_count}</td><td>{row.incomplete_count}</td><td>{row.on_time_count}</td>
          <td>{row.on_time_rate === null ? 'Unavailable' : `${(row.on_time_rate * 100).toFixed(1)}%`}</td>
          <td>{row.mean_actual_lead_days === null ? 'Unavailable' : `${row.mean_actual_lead_days} days`}</td>
        </tr>)}</tbody></table><p className="insights-table-hint">Scroll horizontally to inspect all delivery measures.</p></div></details></>)}
    </section>
    <section className="panel" aria-labelledby="abc-heading"><div className="panel-heading"><div>
      <p className="eyebrow">Last 12 months</p><h2 id="abc-heading">Product value classification</h2></div></div>
      <p className="muted">Class A products account for the largest share of value. Use them to decide what to review first.</p>
      {abc.isPending && <p role="status">Loading sales value…</p>}
      {abc.isError && <p role="alert">Sales value unavailable. <button type="button" onClick={() => void abc.refetch()}>Retry</button></p>}
      {abc.data && <>
          {abc.data.groups.length === 0 && <p>No comparable value is available. Record sales history with currency, or product cost and cost currency.</p>}
          {abc.data.groups.map(group => <p className="predictive-notice" key={`${group.valuation_basis}-${group.currency}`}>
            {group.valuation_basis === 'annual_consumption_cost' ? 'Annual consumption cost' : 'Annualized sales-revenue proxy'} · {group.currency} {group.total_annual_value} · {group.classified_count} classified
          </p>)}
          <dl className="manager-metrics">{['A', 'B', 'C'].map(group => <div key={group}>
            <dt>Class {group}</dt><dd>{abc.data?.items.filter(item => item.abc_class === group).length ?? 0} products</dd>
          </div>)}</dl>
          <details className="optional-fields"><summary>View product breakdown</summary>
          <div className="table-scroll" tabIndex={0} role="region" aria-label="Product value classification table"><table className="data-table"><thead><tr><th scope="col">Product</th>
            <th scope="col">Sales records</th><th scope="col">Units</th><th scope="col">Annual value</th><th scope="col">Basis</th><th scope="col">ABC</th>
          </tr></thead><tbody>{abc.data.items.map(row => <tr key={row.product_id}><th scope="row">{row.name}</th>
            <td>{row.observation_count}</td><td>{row.units_sold}</td><td>{row.value === null ? 'Unavailable' : `${row.currency} ${row.value}`}</td>
            <td>{row.valuation_basis === 'annual_consumption_cost' ? 'Consumption cost' : row.valuation_basis ? 'Revenue proxy' : row.reason?.replaceAll('_', ' ')}</td>
            <td>{row.abc_class ?? 'Unavailable'}</td>
          </tr>)}</tbody></table><p className="insights-table-hint">Scroll horizontally to inspect all value measures.</p></div></details></>}
    </section>
    </div>}
    {showAlerts && <section className="panel" aria-labelledby="alert-heading"><div className="panel-heading"><div>
      <h2 id="alert-heading">Stockout episodes</h2></div></div>
      <p className="muted">Check whether the stock at a warehouse is likely to cover the next seven days.</p>
      {role === 'writer' && <form className="insights-form" onSubmit={event => {
        event.preventDefault(); setEvaluation(null); evaluate.mutate()
      }}><div className="form-field"><label htmlFor="stockout-product">Product</label><select id="stockout-product" required value={productId} onChange={event => setProductId(event.target.value)}>
        <option value="">Choose product</option>
        {catalog.data?.map(item => <option key={item.product_id} value={item.product_id}>{item.name}</option>)}
      </select></div>
      <div className="form-field"><label htmlFor="stockout-warehouse">Warehouse</label><select id="stockout-warehouse" required value={warehouseId} onChange={event => setWarehouseId(event.target.value)}>
        <option value="">Choose warehouse</option>
        {warehouses.data?.map(item => <option key={item.warehouse_id} value={item.warehouse_id}>{item.name}</option>)}
      </select></div>
        <button className="button button-outline" type="submit" disabled={evaluate.isPending || catalog.isPending || warehouses.isPending}>Evaluate location</button>
      </form>}
      {(catalog.isError || warehouses.isError) && <p role="alert">Could not load the product and warehouse choices.</p>}
    {evaluation && <p role="status">{evaluation}</p>}
      <label className="insights-status">Status <select aria-label="Alert status" value={state} onChange={event => {
        setState(event.target.value as typeof state); setOffset(0)
      }}>
        <option value="open">Open</option><option value="acknowledged">Acknowledged</option><option value="resolved">Resolved</option>
      </select></label>
      {alerts.isPending && <p role="status">Loading alerts…</p>}
      {alerts.isError && <p role="alert">Alerts unavailable. <button type="button" onClick={() => void alerts.refetch()}>Retry</button></p>}
      {transition.isError && <p role="alert">Alert changed or access ended. Refresh and retry.</p>}
      {alerts.data && (alerts.data.items.length === 0 ? <p>No {state} episodes. Evaluate a stock location after sales history exists.</p> :
        <div className="table-scroll" tabIndex={0} role="region" aria-label="Stockout episodes table"><table className="data-table"><thead><tr><th scope="col" tabIndex={0} data-help={helpFor('Product / warehouse')}>Product / warehouse</th>
          <th scope="col" tabIndex={0} data-help={helpFor('Available')}>Available</th><th scope="col" tabIndex={0} data-help={helpFor('Seven-day estimate')}>Seven-day estimate</th><th scope="col" tabIndex={0} data-help={helpFor('Sales days')}>Sales days</th>
          <th scope="col" tabIndex={0} data-help={helpFor('Created by')}>Created by</th><th scope="col" tabIndex={0} data-help={helpFor('Action')}>Action</th></tr></thead><tbody>
          {alerts.data.items.map(item => <tr key={item.alert_id}><th scope="row">{item.product_name}<small>{item.warehouse_name}</small></th>
            <td>{item.available_stock}</td><td>{item.predicted_seven_day_demand}</td><td>{item.observed_sales_days}</td>
            <td>{item.created_by}</td><td>{role === 'writer' && item.status !== 'resolved' ?
              <button type="button" className="button button-outline" disabled={transition.isPending}
                onClick={() => transition.mutate({ item, action: item.status === 'open' ? 'acknowledge' : 'resolve' })}>
                {item.status === 'open' ? 'Acknowledge' : 'Resolve'}</button> : 'Read only'}</td>
          </tr>)}</tbody></table><p className="insights-table-hint">Scroll horizontally to inspect alert details and actions.</p></div>)}
      {alerts.data && <div className="insights-pages"><button type="button" className="button button-outline"
        disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 25))}>Previous</button>
        <span>Showing {alerts.data.items.length ? offset + 1 : 0}–{offset + alerts.data.items.length}</span>
        <button type="button" className="button button-outline" disabled={alerts.data.items.length < 25}
          onClick={() => setOffset(offset + 25)}>Next</button></div>}
    </section>}
  </>
}
