import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { apiGet } from '../api/client'
import { useAuth } from '../auth-context'

type Validation = { mae: number, count: number }
type ModelReport = { model: { selected_method: string, horizon_days: number,
  validation_metrics: Record<string, Validation>, test_metrics: { count: number, mae: number, wape: number | null } } }
type Policy = { policy: string, demand_units: number, filled_units: number, fill_rate: number | null, stockout_days: number }
const methodNames: Record<string, string> = {
  naive: 'Last observed value', moving_average: 'Moving average', exponential_smoothing: 'Exponential smoothing',
  trend: 'Trend', seasonal: 'Weekly seasonal average', ensemble: 'Statistical ensemble', arima: 'ARIMA(1,0,0)',
  random_forest: 'Random forest', gradient_boosting: 'Histogram gradient boosting', xgboost: 'XGBoost',
}
const sources = [
  ['Walmart M5', 'Forecast training', '24 item and store histories of daily sales. This trained and tested the 28-day demand model.'],
  ['FreshRetailNet-50K', 'Stockout study', 'Historical stockout flags help test a separate way to identify shortage risk.'],
  ['DataCo Supply Chain', 'Delivery study', 'Scheduled and recorded delivery times help test delivery analysis.'],
  ['UCI Online Retail II', 'Transaction study', 'Historical invoice lines support a separate sales forecasting check.'],
] as const

function EvidenceBars({ rows, limit, label }: {
  rows: { name: string, value: number, display: string, help: string }[], limit: number, label: string
}) {
  return <ul className="evidence-bars" aria-label={label}>
    {rows.map(row => <li key={row.name} tabIndex={0} data-help={row.help}>
      <div><span>{row.name}</span><strong>{row.display}</strong></div>
      <div className="bar-track" aria-hidden="true"><span style={{ width: `${Math.max(0, Math.min(100, row.value / limit * 100))}%` }} /></div>
    </li>)}
  </ul>
}

export function TrainingGuide() {
  const { session } = useAuth()
  const model = useQuery({ queryKey: ['training-model', session],
    queryFn: ({ signal }) => apiGet<ModelReport>('/api/v1/predictive', signal) })
  const replay = useQuery({ queryKey: ['training-replay', session],
    queryFn: ({ signal }) => apiGet<{ summary: Policy[] }>('/api/v1/research', signal) })
  const methods = Object.entries(model.data?.model.validation_metrics ?? {})
    .filter(([name]) => name in methodNames).sort((a, b) => a[1].mae - b[1].mae)
  const heldOut = model.data?.model.test_metrics
  return <>
    <div className="page-heading"><div><h1>Training data &amp; policies</h1>
      <p className="muted">The data, models, and decision rules behind AI IMS.</p></div></div>
    <section aria-labelledby="training-sources">
      <h2 id="training-sources">What we used</h2>
      <div className="training-sources">{sources.map(([name, purpose, detail]) =>
        <article className="panel" key={name} tabIndex={0} data-help={detail}>
          <p className="eyebrow">{purpose}</p><h3>{name}</h3><p>{detail}</p>
        </article>)}</div>
      <p className="muted">Dexter’s illustrative inventory records are separate from these public datasets.</p>
    </section>
    <div className="dashboard-grid training-grid">
      <section className="panel" aria-labelledby="training-model">
        <h2 id="training-model">How we chose the forecast model</h2>
        <p><strong>XGBoost</strong> combines many small decision trees. It uses yesterday’s sales,
          sales a week ago, recent averages, day of the week, and an item/store identifier.</p>
        <p>We trained on earlier days, compared ten methods on later days, and tested the winning method on days held back until the end.</p>
        {model.isPending && <p role="status">Loading model results…</p>}
        {model.isError && <p role="alert">Model results are unavailable. <button onClick={() => void model.refetch()}>Retry</button></p>}
        {methods.length > 0 && <>
          <h3>Average validation error</h3><p className="muted">Units per item per day. Shorter bars mean smaller errors. Scale starts at zero.</p>
          <EvidenceBars label="Average validation error by model" limit={Math.max(...methods.map(([, metric]) => metric.mae))}
            rows={methods.slice(0, 5).map(([name, metric]) => ({
              name: methodNames[name], value: metric.mae, display: metric.mae.toFixed(3),
              help: `${methodNames[name]} missed by ${metric.mae.toFixed(3)} units per item per day on average in validation.`,
            }))} />
        </>}
        {heldOut && <p tabIndex={0} data-help="These results come from later days held back until after the model was chosen.">
          <strong>Final test:</strong> {heldOut.count.toLocaleString()} predictions, with an average error of {heldOut.mae.toFixed(3)} units.
          {heldOut.wape !== null && <> Total absolute error was {heldOut.wape.toFixed(1)}% of recorded demand.</>} Treat forecasts as estimates.</p>}
        <details className="optional-fields"><summary>All models and exact results</summary>
          <p className="muted">The statistical ensemble combines a moving average, exponential smoothing, a trend, and a weekly seasonal average.</p>
          <ul className="guide-list">{methods.map(([name, metric]) =>
            <li key={name}>{methodNames[name]} · {metric.mae.toFixed(3)} average error{model.data?.model.selected_method === name && ' · selected'}</li>)}</ul>
          <Link to="/training/model">Inspect forecast and model evidence</Link>
        </details>
      </section>
      <section className="panel" aria-labelledby="training-policies">
        <h2 id="training-policies">Did the forecast help reordering?</h2>
        <p>We replayed the same historical demand under two policies. Starting stock and supplier lead times were simulated.</p>
        {replay.isPending && <p role="status">Loading policy results…</p>}
        {replay.isError && <p role="alert">Policy results are unavailable. <button onClick={() => void replay.refetch()}>Retry</button></p>}
        {replay.data && <>
          <h3>Share of demand filled</h3><p className="muted">The bars run from 0% to 100%.</p>
          <EvidenceBars label="Share of demand filled by reorder policy" limit={100} rows={replay.data.summary.map(row => ({
            name: row.policy === 'fixed_threshold' ? 'Fixed threshold' : 'Forecast-assisted',
            value: 100 * (row.fill_rate ?? 0), display: row.fill_rate === null ? 'Unavailable' : `${(100 * row.fill_rate).toFixed(2)}%`,
            help: `Filled ${row.filled_units.toLocaleString()} of ${row.demand_units.toLocaleString()} requested units. ${row.stockout_days} stockout days.`,
          }))} />
          <p>In this replay, forecast assistance filled three more units. Both policies had 21 stockout days.</p>
        </>}
        <Link to="/research">View historical policy comparison</Link>
        <h3>Rules used in the Dexter workspace</h3>
        <ul className="guide-list">
          <li><strong>Stockout alert.</strong> If there are sales on at least seven dates in the last 30 days, divide units sold by 30 and multiply by seven. Compare that estimate with available stock.</li>
          <li><strong>Reorder review.</strong> Round the projected shortage up to a whole unit. The editor checks incoming stock, supplier timing, and order size before saving.</li>
          <li><strong>Supplier and ABC insights.</strong> Use dated inbound deliveries for on-time rates. Compare product value within the same currency.</li>
        </ul>
      </section>
    </div>
    <section className="panel training-flow" aria-labelledby="system-flow">
      <h2 id="system-flow">How information moves through the system</h2>
      <ol className="training-sources">
        <li tabIndex={0} data-help="React sends the form to FastAPI, which validates it and saves it in PostgreSQL."><strong>1. Record</strong><p>Enter stock and orders. The server checks and stores the records.</p></li>
        <li tabIndex={0} data-help="The Dexter alert uses its own sales records. The 28-day historical forecast comes from XGBoost."><strong>2. Estimate</strong><p>Use sales history to estimate demand.</p></li>
        <li tabIndex={0} data-help="The review shows available stock, expected demand, and the estimated gap."><strong>3. Review</strong><p>A manager checks the shortage against upcoming deliveries.</p></li>
        <li tabIndex={0} data-help="Only an editor can save a purchase order. The forecast and review never place one."><strong>4. Act</strong><p>An editor may save an order after checking the draft.</p></li>
      </ol>
      <details className="optional-fields"><summary>Research sources and detailed results</summary><div className="guide-list">
        <Link to="/datasets">Browse research datasets</Link><Link to="/training/model">See forecast and model checks</Link>
        <Link to="/research">Compare ordering policies</Link></div></details>
    </section>
  </>
}
