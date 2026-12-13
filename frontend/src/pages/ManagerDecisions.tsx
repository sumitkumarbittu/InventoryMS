import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { apiGet } from '../api/client'
import { helpFor } from '../context-help'
import { useAuth } from '../auth-context'

type Alert = { alert_id: number, product_id: number, product_name: string, warehouse_name: string,
  available_stock: number, predicted_seven_day_demand: number | string }
type Forecast = { series_id: string, forecast_28_day_units: number }
type ForecastDetail = { days: { horizon_day: number, actual: number, predicted: number }[] }

export function ManagerDecisions({ mode }: { mode: 'forecast' | 'review' }) {
  const { role, session } = useAuth()
  const [selection, setSelection] = useState('')
  const [reviewed, setReviewed] = useState(false)
  const forecast = useQuery({ queryKey: ['manager-forecast', session], enabled: mode === 'forecast',
    queryFn: ({ signal }) => apiGet<{ items: Forecast[] }>('/api/v1/predictive', signal) })
  const alerts = useQuery({ queryKey: ['manager-alerts', session], enabled: mode === 'review',
    queryFn: async ({ signal }) => {
      const reports = await Promise.all(['open', 'acknowledged'].map(state =>
        apiGet<{ items: Alert[] }>(`/api/v1/alerts?state=${state}&limit=25`, signal)))
      return reports.flatMap(report => report.items)
    } })
  const sample = forecast.data?.items.find(item => item.series_id === selection) ?? forecast.data?.items[0]
  const detail = useQuery({ queryKey: ['manager-forecast-detail', sample?.series_id, session], enabled: !!sample,
    queryFn: ({ signal }) => apiGet<ForecastDetail>(`/api/v1/predictive/series/${sample?.series_id}`, signal) })
  const openAlerts = alerts.data ?? []
  const alert = openAlerts.find(item => String(item.alert_id) === selection) ?? openAlerts[0]
  const shortage = alert ? Math.max(0, Math.ceil(Number(alert.predicted_seven_day_demand) - alert.available_stock)) : 0
  const isForecast = mode === 'forecast'
  return <>
    <div className="page-heading"><div><h1>{isForecast ? 'Demand Forecasts' : 'Reorder Recommendations'}</h1>
      <p className="muted">{isForecast ? 'See an example of expected demand over four weeks.' : 'Review a stock shortage before deciding whether to reorder.'}</p></div>
      <Link to="/training" className="button button-outline" aria-label="How this works">? <span>How it works</span></Link></div>
    {isForecast ? <section className="panel manager-card" aria-label="Demand forecast">
      {forecast.isPending && <p role="status">Loading forecasts…</p>}
      {forecast.isError && <p role="alert">Could not load forecasts. <button onClick={() => void forecast.refetch()}>Retry</button></p>}
      {sample && <>
        <label className="form-field">Historical example<select data-help={helpFor('Historical example')} value={sample.series_id}
          onChange={event => setSelection(event.target.value)}>
          {forecast.data?.items.map((item, index) => <option key={item.series_id} value={item.series_id}>Example {index + 1}</option>)}
        </select></label>
        <h2>{Math.round(sample.forecast_28_day_units)} units expected</h2>
        <p className="muted">Across 28 days in the selected historical example.</p>
        {detail.isPending && <p role="status">Loading weekly demand…</p>}
        {detail.isError && <p role="alert">Weekly demand is unavailable.</p>}
        {detail.data && <dl className="manager-metrics">{[0, 1, 2, 3].map(week => <div key={week} tabIndex={0} data-help={helpFor(`Week ${week + 1}`)}>
          <dt>Week {week + 1}</dt><dd>{Math.round(detail.data.days.slice(week * 7, week * 7 + 7)
            .reduce((total, day) => total + day.predicted, 0))} units</dd></div>)}</dl>}
      </>}
    </section> : <section className="panel manager-card" aria-labelledby="manager-trial">
      <h2 id="manager-trial">Guided reorder review</h2>
      {alerts.isPending && <p role="status">Checking open alerts…</p>}
      {alerts.isError && <p role="alert">Could not load alerts. <button onClick={() => void alerts.refetch()}>Retry</button></p>}
      {alerts.data && !alert && <p>There are no active shortages to review. <Link to="/stockouts">Check stockout alerts</Link> or <Link to="/training/model">view a historical example</Link>.</p>}
      {alert && <>
        <label className="form-field">1. Choose a shortage<select data-help="Choose the product and warehouse whose shortage you want to review." value={String(alert.alert_id)} onChange={event => {
          setSelection(event.target.value); setReviewed(false)
        }}>{openAlerts.map(item => <option key={item.alert_id} value={item.alert_id}>{item.product_name} · {item.warehouse_name}</option>)}</select></label>
        <h3>2. Check the suggested quantity</h3>
        <dl className="manager-metrics"><div tabIndex={0} data-help={helpFor('Available')}><dt>Available</dt><dd>{alert.available_stock} units</dd></div>
          <div tabIndex={0} data-help={helpFor('Expected in 7 days')}><dt>Expected in 7 days</dt><dd>{Math.ceil(Number(alert.predicted_seven_day_demand))} units</dd></div>
          <div tabIndex={0} data-help={helpFor('Estimated gap')}><dt>Estimated gap</dt><dd>{shortage} units</dd></div></dl>
        <p>Check incoming stock, supplier lead time, and minimum order size before buying.</p>
        {reviewed ? <div className="manager-action" role="status"><strong>3. Review complete.</strong> {role === 'writer'
          ? <Link className="button button-primary" to={`/orders?draft_product=${alert.product_id}&draft_quantity=${shortage}`}>Open order draft</Link>
          : <span>An editor can prepare the order.</span>}</div>
          : <button type="button" className="button button-primary" onClick={() => setReviewed(true)}>Mark reviewed</button>}
      </>}
    </section>}
  </>
}
