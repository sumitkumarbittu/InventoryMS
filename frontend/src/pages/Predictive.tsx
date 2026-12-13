import { useQuery } from '@tanstack/react-query'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { apiGet } from '../api/client'
import { useAuth } from '../auth-context'
import './Predictive.css'

type Item = { series_id: string, observed_source: string, stock_source: string, supplier_id: string,
  simulated_on_hand: number, simulated_lead_days: number, forecast_28_day_units: number,
  reorder_point: number, suggested_units: number, risk_score: number, risk_kind: string }
type Supplier = { supplier_id: string, simulated_item_count: number, observed_delivery_count: number,
  on_time_rate: number | null, lead_days_range: number[] }
type Metric = { count: number, mae: number, rmse: number, bias: number, wape: number | null,
  wape_denominator: number, mape: number | null, mape_count: number, mase: number | null }
type Overview = { scope: string, observed_source: string, stock_source: string, items: Item[], suppliers: Supplier[],
  model: { selected_method: string, selection_metric: string, validation_metrics: Record<string, Metric>,
    test_metrics: Metric, interval: { method: string, radius: number, test_empirical_coverage: number },
    horizon_days: number, validation_origins: string[], test_origins: string[] },
  processing: { state: string, source_hash: string, forecast_hash: string, decision_hash: string },
  notifications: { kind: string, series_id: string, message: string }[] }
type Detail = { series_id: string, source: string, stock_source: string, origin: string,
  interval_method: string, simulated_initial_on_hand: number,
  classification: { demand_pattern: string, basis: string, abc_class: string | null, abc_reason: string },
  days: { horizon_day: number, actual: number, predicted: number, lower: number, upper: number,
    projected_balance_without_orders: number }[] }
type StockAlert = { alert_id: number, product_name: string, warehouse_name: string, available_stock: number, predicted_seven_day_demand: number }
type Tab = 'forecasts' | 'replenishment' | 'suppliers' | 'model'

function ForecastChart({ detail }: { detail: Detail }) {
  const peak = Math.max(1, ...detail.days.map(row => Math.max(row.actual, row.upper)))
  const line = (field: 'actual' | 'predicted') => detail.days.map((row, index) =>
    `${index / Math.max(1, detail.days.length - 1) * 100},${95 - row[field] / peak * 85}`).join(' ')
  return <div className="predictive-chart">
    <svg viewBox="0 0 100 100" preserveAspectRatio="none" role="img"
      aria-label={`Observed and predicted daily units for ${detail.series_id} across ${detail.days.length} days`}>
      <polyline points={line('actual')} className="observed-line" fill="none" vectorEffect="non-scaling-stroke" />
      <polyline points={line('predicted')} className="predicted-line" fill="none" vectorEffect="non-scaling-stroke" />
    </svg>
    <div className="predictive-legend"><span><i className="observed-key" />Observed M5 units</span>
      <span><i className="predicted-key" />Forecast units</span></div>
    <p className="muted">28 days after {detail.origin}. {detail.interval_method}. The interval is not a calibrated probability.</p>
    <dl className="predictive-detail-facts"><div><dt>Simulated initial stock</dt><dd>{detail.simulated_initial_on_hand} units</dd></div>
      <div><dt>Projected balance, day 28</dt><dd>{detail.days.at(-1)?.projected_balance_without_orders.toFixed(1)} units</dd></div>
      <div><dt>Demand pattern</dt><dd>{detail.classification.demand_pattern.replaceAll('_', ' ')}</dd></div>
      <div><dt>ABC class</dt><dd>{detail.classification.abc_class ?? 'Unavailable'}</dd></div></dl>
    <p className="muted">Projection assumes no new orders and uses synthetic stock. Negative balance means unfilled forecast demand. Demand pattern uses held-out actuals for descriptive analysis only. {detail.classification.abc_reason}.</p>
  </div>
}

export function Predictive({ initialTab = 'forecasts' }: { initialTab?: Tab }) {
  const { session } = useAuth()
  const [tab, setTab] = useState<Tab>(initialTab)
  const [search, setSearch] = useState('')
  const [onlySuggested, setOnlySuggested] = useState(false)
  const [sort, setSort] = useState<'series' | 'demand' | 'risk'>('series')
  const [selected, setSelected] = useState<string | null>(null)
  const [downloadError, setDownloadError] = useState<string | null>(null)
  const report = useQuery({ queryKey: ['predictive', session],
    queryFn: ({ signal }) => apiGet<Overview>('/api/v1/predictive', signal) })
  const alerts = useQuery({ queryKey: ['reorder-stock-alerts', session], enabled: tab === 'replenishment',
    queryFn: ({ signal }) => apiGet<{ items: StockAlert[] }>('/api/v1/alerts?state=open&limit=25', signal) })
  const detail = useQuery({ queryKey: ['predictive-detail', selected, session], enabled: !!selected,
    queryFn: ({ signal }) => apiGet<Detail>(`/api/v1/predictive/series/${encodeURIComponent(selected ?? '')}`, signal) })
  const items = useMemo(() => {
    const rows = report.data?.items.filter(item => item.series_id.toLowerCase().includes(search.toLowerCase()) &&
      (!onlySuggested || item.suggested_units > 0)) ?? []
    return [...rows].sort((a, b) => sort === 'series' ? a.series_id.localeCompare(b.series_id)
      : sort === 'demand' ? b.forecast_28_day_units - a.forecast_28_day_units
      : b.risk_score - a.risk_score)
  }, [report.data, search, onlySuggested, sort])

  const suggestion = report.data?.items.filter(item => item.suggested_units > 0)
    .sort((a, b) => b.risk_score - a.risk_score)[0]
  const recommendation = report.data?.items.find(item => item.series_id === selected)

  async function download() {
    setDownloadError(null)
    try {
      const response = await fetch('/api/v1/predictive/decisions.csv')
      if (!response.ok) throw new Error('Export failed')
      const objectUrl = URL.createObjectURL(await response.blob())
      const link = document.createElement('a')
      link.href = objectUrl
      link.download = 'predictive-decisions.csv'
      link.click()
      URL.revokeObjectURL(objectUrl)
    } catch { setDownloadError('Decision export failed. Try again.') }
  }

  return <>
    <div className="page-heading"><div><p className="eyebrow">Local research · M5</p>
      <h1>{initialTab === 'replenishment' ? 'Reorder Recommendations' : 'Demand Forecasts'}</h1><p className="muted">Historical forecasts and simulated replenishment decisions, kept separate from live inventory.</p>
    </div></div>
    {report.isPending && <div className="panel loading-panel" role="status">Loading verified predictive artifacts…</div>}
    {report.isError && <div className="panel error-panel" role="alert"><h2>Predictive evidence unavailable</h2>
      <p>{report.error.message}</p><button className="button button-outline" type="button" onClick={() => void report.refetch()}>Try again</button></div>}
    {report.data && <>
      <p className="predictive-notice">Observed demand: Walmart M5. Stock and supplier lead times: deterministic synthetic assumptions. No orders are placed.</p>
      <div className="predictive-tabs" role="tablist" aria-label="Predictive workspaces">
        {(['forecasts', 'replenishment', 'suppliers', 'model'] as const).map((name, index, tabs) => <button key={name}
          role="tab" aria-selected={tab === name} className={tab === name ? 'active' : ''}
          type="button" onClick={() => setTab(name)} onKeyDown={event => {
            const next = event.key === 'ArrowRight' ? (index + 1) % tabs.length
              : event.key === 'ArrowLeft' ? (index + tabs.length - 1) % tabs.length
              : event.key === 'Home' ? 0 : event.key === 'End' ? tabs.length - 1 : null
            if (next !== null) {
              event.preventDefault()
              setTab(tabs[next])
              event.currentTarget.parentElement?.querySelectorAll<HTMLButtonElement>('[role="tab"]')[next]?.focus()
            }
          }}>{name === 'model' ? 'Model and monitoring' : name[0].toUpperCase() + name.slice(1)}</button>)}
      </div>
      {tab === 'replenishment' && <section className="panel decision-guide" aria-labelledby="decision-guide-heading">
      <h2 id="decision-guide-heading">Guided reorder review</h2>
      <p>Review open stockout alerts for Dexter. The seven-day gap shows how many more units would cover the estimated shortage.</p>
      {alerts.isPending && <p role="status">Loading open alerts…</p>}
      {alerts.isError && <p role="alert">Open stockout alerts are unavailable.</p>}
      {alerts.data?.items.length === 0 && <p>No open stockout alerts. Evaluate a location from Stockout Alerts.</p>}
      {alerts.data && alerts.data.items.length > 0 && <ul className="guide-list">
        {alerts.data.items.map(item => <li key={item.alert_id}><strong>{item.product_name}</strong> at {item.warehouse_name}.
          {' '}{item.available_stock} available, {item.predicted_seven_day_demand} units expected,
          {' '}{Math.max(0, Math.ceil(item.predicted_seven_day_demand - item.available_stock))} units to cover the estimated gap.</li>)}
      </ul>}
      <Link to="/stockouts">Review stockout alerts</Link>
      <h3>Historical recommendation trial</h3>
      <p>Follow a separate M5 example to see how the historical model and simulated stock produce a recommendation.</p>
      {suggestion && <button className="button button-primary" type="button" onClick={() => {
        setSelected(suggestion.series_id); setSearch(suggestion.series_id)
      }}>Review highest-risk suggestion</button>}
      {recommendation && <p role="status"><strong>{recommendation.series_id}</strong> ·
        {recommendation.simulated_on_hand} units on hand · Reorder point {recommendation.reorder_point} ·
        Suggested quantity {recommendation.suggested_units} units.</p>}
      <Link to="/orders">Open orders for manual entry</Link>
    </section>}
    {(tab === 'forecasts' || tab === 'replenishment') && <div className="predictive-layout">
        <section className="panel" aria-label={tab === 'forecasts' ? 'Forecast series' : 'Replenishment decisions'}>
          <div className="panel-heading"><div><p className="eyebrow">{items.length} of {report.data.items.length} item series</p>
            <h2>{tab === 'forecasts' ? 'Demand outlook' : 'Decision review'}</h2></div>
            {tab === 'replenishment' && <button className="button button-outline" type="button" onClick={() => void download()}>Export decisions CSV</button>}</div>
          <div className="predictive-filters"><label>Find series<input value={search} onChange={event => setSearch(event.target.value)} placeholder="Search item and store ID" /></label>
            <label>Sort by<select value={sort} onChange={event => setSort(event.target.value as typeof sort)}>
              <option value="series">Series ID</option><option value="demand">Forecast demand</option><option value="risk">Risk score</option></select></label>
            <label className="predictive-check"><input type="checkbox" checked={onlySuggested}
              onChange={event => setOnlySuggested(event.target.checked)} />Suggested orders only</label></div>
          {downloadError && <p role="alert" className="form-error">{downloadError}</p>}
          {items.length === 0 ? <div className="empty-state"><strong>No matching series</strong>
            <p>Adjust the search or turn off the suggested-order filter to see the evaluated M5 series.</p>
            <button type="button" className="button button-outline" onClick={() => { setSearch(''); setOnlySuggested(false) }}>Clear filters</button></div>
            : <><div className="table-scroll predictive-table"><table className="data-table"><thead><tr><th scope="col">Item / store</th>
              <th scope="col">28-day units</th><th scope="col">Simulated on-hand</th>
              <th scope="col">Suggest</th><th scope="col">Risk score</th></tr></thead><tbody>{items.map(item =>
                <tr key={item.series_id}><th scope="row"><button className="predictive-row-link" type="button"
                  onClick={() => setSelected(item.series_id)}>{item.series_id}</button></th>
                  <td>{item.forecast_28_day_units.toFixed(1)}</td><td>{item.simulated_on_hand}</td>
                  <td>{item.suggested_units}</td><td>{item.risk_score.toFixed(1)} / 100</td></tr>)}</tbody></table></div>
              <div className="predictive-mobile-records">{items.map(item => <article key={item.series_id}>
                <button className="predictive-row-link" type="button" onClick={() => setSelected(item.series_id)}>{item.series_id}</button>
                <dl><div><dt>28-day forecast</dt><dd>{item.forecast_28_day_units.toFixed(1)} units</dd></div>
                  <div><dt>Simulated on-hand</dt><dd>{item.simulated_on_hand}</dd></div>
                  <div><dt>Suggested units</dt><dd>{item.suggested_units}</dd></div>
                  <div><dt>Risk score</dt><dd>{item.risk_score.toFixed(1)} / 100</dd></div></dl>
              </article>)}</div></>}
        </section>
        <section className="panel predictive-detail" aria-label="Forecast detail">
          <div className="panel-heading"><div><p className="eyebrow">Series detail</p><h2>{selected ?? 'Select a series'}</h2></div></div>
          {!selected && <div className="empty-state"><strong>Choose an item series</strong><p>Select a row to inspect its observed and predicted 28-day demand.</p></div>}
          {selected && detail.isPending && <p role="status">Loading the selected series…</p>}
          {selected && detail.isError && <div role="alert"><p>Series detail unavailable.</p>
            <button className="button button-outline" type="button" onClick={() => void detail.refetch()}>Try again</button></div>}
          {detail.data && <ForecastChart detail={detail.data} />}
        </section>
      </div>}
      {tab === 'suppliers' && <section className="panel" aria-label="Supplier assumptions"><div className="panel-heading"><div>
        <p className="eyebrow">Synthetic assignments</p><h2>Supplier context</h2></div></div>
        <p className="muted">Lead times come from the synthetic Phase 06 fixture. No observed delivery history supports a reliability rate.</p>
        <div className="table-scroll" tabIndex={0} role="region" aria-label="Supplier assumptions table"><table className="data-table"><thead><tr><th>Supplier ID</th><th>Assigned M5 series</th><th>Assumed lead days</th><th>Observed on-time rate</th></tr></thead>
          <tbody>{report.data.suppliers.map(supplier => <tr key={supplier.supplier_id}><th scope="row">{supplier.supplier_id}</th>
            <td>{supplier.simulated_item_count}</td><td>{supplier.lead_days_range.join('–')}</td>
            <td>{supplier.on_time_rate === null ? 'Unavailable · no deliveries' : `${(supplier.on_time_rate * 100).toFixed(1)}%`}</td></tr>)}</tbody></table></div></section>}
      {tab === 'model' && <div className="predictive-layout"><section className="panel"><div className="panel-heading"><div>
        <p className="eyebrow">Validation selection</p><h2>Model comparison</h2></div></div>
        <p className="muted">Selected by {report.data.model.selection_metric} on three chronological validation origins. Test results did not select the model.</p>
        <div className="table-scroll" tabIndex={0} role="region" aria-label="Model comparison table"><table className="data-table"><thead><tr><th>Method</th><th>Validation MAE</th><th>Samples</th></tr></thead>
          <tbody>{Object.entries(report.data.model.validation_metrics).sort((a, b) => a[1].mae - b[1].mae).map(([name, metric]) =>
            <tr key={name}><th scope="row">{name.replaceAll('_', ' ')}{name === report.data.model.selected_method ? ' · selected' : ''}</th>
              <td>{metric.mae.toFixed(3)}</td><td>{metric.count.toLocaleString()}</td></tr>)}</tbody></table></div></section>
        <section className="panel"><div className="panel-heading"><div><p className="eyebrow">Held-out outcomes</p><h2>Monitoring baseline</h2></div></div>
          <dl className="dataset-facts"><div><dt>Test MAE</dt><dd>{report.data.model.test_metrics.mae.toFixed(3)} units</dd></div>
            <div><dt>Test WAPE</dt><dd>{report.data.model.test_metrics.wape?.toFixed(1) ?? 'Undefined'}%</dd></div>
            <div><dt>Empirical interval coverage</dt><dd>{(report.data.model.interval.test_empirical_coverage * 100).toFixed(1)}%</dd></div>
            <div><dt>Horizon</dt><dd>{report.data.model.horizon_days} days</dd></div></dl>
          <p className="muted">{report.data.model.interval.method}. This is descriptive coverage, not a calibrated confidence claim.</p>
          <div className="predictive-job"><strong>Research processing: {report.data.processing.state}</strong>
            <span>Forecast and decision hashes verified from local artifacts. No processing job is running.</span></div>
        </section></div>}
      {tab === 'replenishment' && <section className="panel predictive-notifications" aria-label="Decision notifications"><div className="panel-heading"><div>
        <p className="eyebrow">Review queue</p><h2>Suggestions requiring review</h2></div></div>
        {report.data.notifications.length ? <ul>{report.data.notifications.map(item => <li key={item.series_id}>
          <button type="button" className="predictive-row-link" onClick={() => setSelected(item.series_id)}>{item.series_id}</button>
          <span>{item.message}. No order was placed.</span></li>)}</ul>
          : <div className="empty-state"><strong>No suggestions in this scenario</strong><p>The synthetic stock assumptions produce no suggested orders for these series.</p></div>}
      </section>}
    </>}
  </>
}
