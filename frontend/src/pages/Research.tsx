import { useQuery } from '@tanstack/react-query'
import { useMemo, useState } from 'react'
import { apiGet } from '../api/client'
import { useAuth } from '../auth-context'
import './Research.css'

type PolicySummary = { policy: string, scenarios: number, demand_units: number, filled_units: number,
  lost_units: number, fill_rate: number | null, stockout_days: number, stockout_day_rate: number,
  average_closing_inventory: number, holding_unit_day_proxy: number, order_count: number, ordered_units: number }
type SourceEvaluation = { dataset: string, task: string, test_rows?: number, evaluated_code_days?: number,
  precision?: number | null, recall?: number | null, scheduled_days_mae?: number,
  training_median_days_mae?: number, mae_units_per_code_day?: number, wape?: number | null,
  risk_label_disagreements?: number, limitation: string }
type Overview = { scope: string, manifest: { m5: { selected_method: string, test_origins: string[],
  series_count: number, forecast_mae: number, forecast_rmse: number, forecast_wape: number,
  forecast_observations: number }, scenario_count: number, common_assumptions: { horizon_days: number,
  unfilled_demand: string, cost: string }, input_sha256: Record<string, string> },
  summary: PolicySummary[], scenarios: { origin: string, series_id: string }[],
  source_evaluations: SourceEvaluation[] }
type Daily = { day: number, demand: number, filled: number, lost: number, closing_stock: number,
  received: number, ordered: number }
type Detail = { origin: string, series_id: string, daily: Record<string, Daily[]>,
  results: { policy: string, fill_rate: string, stockout_days: string, ordered_units: string,
    average_closing_inventory: string }[] }

function percent(value: number | null) { return value === null ? 'Undefined' : `${(value * 100).toFixed(1)}%` }

function StockChart({ detail }: { detail: Detail }) {
  const fixed = detail.daily.fixed_threshold
  const assisted = detail.daily.forecast_assisted
  const peak = Math.max(1, ...fixed.map(row => row.closing_stock), ...assisted.map(row => row.closing_stock))
  const line = (rows: Daily[]) => rows.map((row, index) =>
    `${(index / Math.max(1, rows.length - 1) * 100).toFixed(2)},${(95 - row.closing_stock / peak * 85).toFixed(2)}`).join(' ')
  return <div className="research-chart">
    <svg viewBox="0 0 100 100" preserveAspectRatio="none" role="img"
      aria-label={`Closing stock across 28 days for ${detail.series_id}: fixed threshold and forecast assisted`}>
      <polyline points={line(fixed)} fill="none" stroke="var(--ink)" strokeWidth="2" vectorEffect="non-scaling-stroke" />
      <polyline points={line(assisted)} fill="none" stroke="var(--accent)" strokeWidth="2" vectorEffect="non-scaling-stroke" />
    </svg>
    <div className="research-chart-labels"><span>Day 1</span><span>Day 28</span></div>
    <div className="predictive-legend"><span><i className="observed-key" />Fixed threshold</span>
      <span><i className="predicted-key" />Forecast assisted</span></div>
  </div>
}

export function Research() {
  const { session } = useAuth()
  const [originChoice, setOriginChoice] = useState('')
  const [seriesChoice, setSeriesChoice] = useState('')
  const [downloadError, setDownloadError] = useState<string | null>(null)
  const overview = useQuery({ queryKey: ['research', session],
    queryFn: ({ signal }) => apiGet<Overview>('/api/v1/research', signal) })
  const origins = useMemo(() => [...new Set(overview.data?.scenarios.map(row => row.origin) ?? [])], [overview.data])
  const origin = origins.includes(originChoice) ? originChoice : origins[0]
  const series = overview.data?.scenarios.filter(row => row.origin === origin).map(row => row.series_id) ?? []
  const selected = series.includes(seriesChoice) ? seriesChoice : series[0]
  const detail = useQuery({ queryKey: ['research-scenario', session, origin, selected],
    enabled: !!origin && !!selected,
    queryFn: ({ signal }) => apiGet<Detail>(`/api/v1/research/scenario/${encodeURIComponent(origin)}/${encodeURIComponent(selected)}`,
      signal) })

  async function exportReport(format: 'csv' | 'json' | 'svg') {
    setDownloadError(null)
    try {
      const response = await fetch(`/api/v1/research/report.${format}`)
      if (!response.ok) throw new Error('Research report unavailable')
      const objectUrl = URL.createObjectURL(await response.blob())
      const link = document.createElement('a')
      link.href = objectUrl
      link.download = format === 'csv' ? 'policy-comparison.csv' : format === 'svg' ? 'policy-comparison.svg' : 'research-report.json'
      link.click()
      URL.revokeObjectURL(objectUrl)
    } catch { setDownloadError('Research export failed. Try again.') }
  }

  return <>
    <div className="page-heading"><div><p className="eyebrow">Historical laboratory · M5 demand</p>
      <h1>Research</h1><p className="muted">Reproducible replenishment replay and independent source evaluations.</p>
    </div></div>
    {overview.isPending && <div className="panel loading-panel" role="status">Loading verified research artifacts…</div>}
    {overview.isError && <div className="panel error-panel" role="alert"><h2>Research evidence unavailable</h2>
      <p>{overview.error.message}</p><button className="button button-outline" type="button"
        onClick={() => void overview.refetch()}>Try again</button></div>}
    {overview.data && <>
      <p className="predictive-notice">M5 demand is observed. Initial stock and supplier lead days are deterministic synthetic assumptions. No operational orders are placed.</p>
      <section className="panel" aria-label="Policy comparison"><div className="panel-heading"><div>
        <p className="eyebrow">{overview.data.manifest.scenario_count} paired scenarios · {overview.data.manifest.common_assumptions.horizon_days} days each</p>
        <h2>Policy comparison</h2></div><div className="research-actions">
        <button className="button button-outline" type="button" onClick={() => void exportReport('csv')}>Export comparison CSV</button>
        <button className="button button-outline" type="button" onClick={() => void exportReport('json')}>Export report JSON</button>
        <button className="button button-outline" type="button" onClick={() => void exportReport('svg')}>Export comparison graph</button>
      </div></div>
      {downloadError && <p className="form-error" role="alert">{downloadError}</p>}
      <div className="table-scroll" tabIndex={0} role="region" aria-label="Policy comparison table"><table className="data-table"><thead><tr><th scope="col">Policy</th>
        <th scope="col">Fill rate</th><th scope="col">Stockout days</th><th scope="col">Average closing units</th>
        <th scope="col">Holding unit-days</th><th scope="col">Orders</th><th scope="col">Ordered units</th></tr></thead>
        <tbody>{overview.data.summary.map(row => <tr key={row.policy}><th scope="row">{row.policy.replace('_', ' ')}</th>
          <td>{percent(row.fill_rate)}</td><td>{row.stockout_days}</td><td>{row.average_closing_inventory.toFixed(2)}</td>
          <td>{row.holding_unit_day_proxy.toFixed(1)}</td><td>{row.order_count}</td><td>{row.ordered_units}</td></tr>)}</tbody></table></div>
      <p className="research-table-hint">Scroll the table horizontally to inspect inventory and order measures.</p>
      <p className="muted research-note">Both policies replay the same held-out demand, initial stock, lead times and 28-day periods. Unfilled demand is lost sales. Holding cost is a unit-day proxy, without a currency assumption.</p>
      </section>

      <div className="research-layout"><section className="panel" aria-label="Scenario inspection"><div className="panel-heading"><div>
        <p className="eyebrow">Paired replay</p><h2>Inspect a scenario</h2></div></div>
        <div className="research-filters"><label>Test origin<select value={origin} onChange={event => { setOriginChoice(event.target.value); setSeriesChoice('') }}>
          {origins.map(value => <option key={value} value={value}>{value}</option>)}</select></label>
          <label>Item / store<select value={selected} onChange={event => setSeriesChoice(event.target.value)}>
            {series.map(value => <option key={value} value={value}>{value}</option>)}</select></label></div>
        {detail.isPending && <p role="status">Loading scenario…</p>}
        {detail.isError && <div role="alert">Scenario unavailable. <button type="button" className="button button-outline"
          onClick={() => void detail.refetch()}>Try again</button></div>}
        {detail.data && <><StockChart detail={detail.data} />
          <div className="table-scroll" tabIndex={0} role="region" aria-label="Scenario inspection table"><table className="data-table"><thead><tr><th scope="col">Policy</th>
            <th scope="col">Fill rate</th><th scope="col">Stockout days</th><th scope="col">Ordered units</th></tr></thead>
            <tbody>{detail.data.results.map(row => <tr key={row.policy}><th scope="row">{row.policy.replace('_', ' ')}</th>
              <td>{percent(Number(row.fill_rate))}</td><td>{row.stockout_days}</td><td>{row.ordered_units}</td></tr>)}</tbody></table></div></>}
      </section>
      <section className="panel" aria-label="Experiment provenance"><div className="panel-heading"><div>
        <p className="eyebrow">Observed versus assumed</p><h2>Experiment record</h2></div></div>
        <dl className="dataset-facts"><div><dt>Forecast model</dt><dd>{overview.data.manifest.m5.selected_method}</dd></div>
          <div><dt>Held-out forecast MAE</dt><dd>{overview.data.manifest.m5.forecast_mae.toFixed(3)} units</dd></div>
          <div><dt>Forecast observations</dt><dd>{overview.data.manifest.m5.forecast_observations}</dd></div>
          <div><dt>Input artifacts</dt><dd>{Object.keys(overview.data.manifest.input_sha256).length} checksum-verified</dd></div></dl>
        <p className="muted">Stock, lead times, safety units and target coverage are assumptions. Forecast accuracy uses observed M5 sales. A policy difference does not establish performance in live operations.</p>
      </section></div>

      <section className="panel" aria-label="Independent dataset evaluations"><div className="panel-heading"><div>
        <p className="eyebrow">Separate provenance</p><h2>Other research sources</h2></div></div>
        <div className="research-source-grid">{overview.data.source_evaluations.map(source => <article key={source.dataset}>
          <h3>{source.dataset === 'freshretail' ? 'FreshRetailNet-50K' : source.dataset === 'dataco' ? 'DataCo' : 'UCI Online Retail II'}</h3>
          <p>{source.task}</p><dl className="dataset-facts"><div><dt>Test observations</dt>
            <dd>{source.test_rows ?? source.evaluated_code_days}</dd></div>
            {source.precision !== undefined && <div><dt>Risk precision / recall</dt><dd>{percent(source.precision)} / {percent(source.recall ?? null)}</dd></div>}
            {source.scheduled_days_mae !== undefined && <div><dt>Scheduled duration MAE</dt><dd>{source.scheduled_days_mae.toFixed(3)} days</dd></div>}
            {source.mae_units_per_code_day !== undefined && <div><dt>Transaction-volume MAE</dt><dd>{source.mae_units_per_code_day.toFixed(3)} units / code-day</dd></div>}
          </dl><p className="muted">{source.limitation}</p></article>)}</div>
      </section>
    </>}
  </>
}
