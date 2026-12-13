import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { apiGet } from '../api/client'
import { useAuth } from '../auth-context'
import './Datasets.css'

type Point = { date: string, value: number }
type Source = {
  id: string
  provenance: { source: string | null, version: string | null, files: number }
  status: 'processed' | 'not_processed'
  validation: string
  processed: { rows: number, bytes: number, sha256: string, date_range: string[], split: {
    train_end: string, validation_end: string, test_end: string
  } | null } | null
  exploratory: { measure: string, last_30_observed_dates: Point[] } | null
  quality: Record<string, number> | null
}
type Catalog = { sources: Source[], research_location: string, raw_records_uploaded_to_supabase: number }

const names: Record<string, string> = {
  m5: 'Walmart M5', freshretail: 'FreshRetailNet-50K',
  dataco: 'DataCo Supply Chain', uci: 'UCI Online Retail II',
}
const uses: Record<string, string> = {
  m5: 'Unit demand forecasting', freshretail: 'Stockout-aware demand research',
  dataco: 'Delivery and logistics analysis', uci: 'Transaction and return analysis',
}
const qualityLabels: Record<string, string> = {
  zero_observed_sales_rows: 'Observed zero-sales rows',
  missing_observed_sales_rows: 'Missing observed sales',
  stockout_censored_rows: 'Stockout-censored rows',
  late_delivery_risk_labels: 'Late-delivery risk labels',
  return_rows: 'Tagged return rows',
}

function Trend({ points, measure }: { points: Point[], measure: string }) {
  const peak = Math.max(1, ...points.map(point => point.value))
  const line = points.map((point, index) => `${(index / Math.max(1, points.length - 1)) * 100},${100 - point.value / peak * 90}`).join(' ')
  return <div className="dataset-chart">
    <svg viewBox="0 0 100 100" preserveAspectRatio="none" role="img"
      aria-label={`${measure} over ${points.length} observed dates`}>
      <polyline points={line} fill="none" stroke="currentColor" strokeWidth="2" vectorEffect="non-scaling-stroke" />
    </svg>
    <div className="dataset-axis"><span>{points[0]?.date}</span><span>{points.at(-1)?.date}</span></div>
  </div>
}

export function Datasets() {
  const { session } = useAuth()
  const [selected, setSelected] = useState('m5')
  const [downloadError, setDownloadError] = useState<string | null>(null)
  const catalog = useQuery({ queryKey: ['datasets', session],
    queryFn: ({ signal }) => apiGet<Catalog>('/api/v1/datasets', signal) })
  const source = catalog.data?.sources.find(item => item.id === selected)

  async function exportSummary() {
    if (!source) return
    setDownloadError(null)
    try {
      const response = await fetch(`/api/v1/datasets/${source.id}/export.csv`)
      if (!response.ok) throw new Error('Summary export failed')
      const objectUrl = URL.createObjectURL(await response.blob())
      const link = document.createElement('a')
      link.href = objectUrl
      link.download = `${source.id}-summary.csv`
      link.click()
      URL.revokeObjectURL(objectUrl)
    } catch {
      setDownloadError('Could not export this summary. Try again.')
    }
  }

  return <>
    <div className="page-heading"><div><p className="eyebrow">Local research data</p>
      <h1>Datasets</h1><p className="muted">Independent source lineage, quality and processing status.</p>
    </div></div>
    {catalog.isPending && <div className="panel loading-panel" role="status">Loading dataset metadata…</div>}
    {catalog.isError && <div className="panel error-panel" role="alert">
      <h2>Dataset metadata unavailable</h2><p>{catalog.error.message}</p>
      <button className="button button-outline" type="button" onClick={() => void catalog.refetch()}>Try again</button>
    </div>}
    {catalog.data && <>
      <p className="dataset-notice">Research files stay local. Phase 06 did not import raw records into Supabase.</p>
      <div className="dataset-layout">
        <section className="panel" aria-label="Research sources">
          <div className="panel-heading"><h2>Sources</h2></div>
          <div className="dataset-source-list">{catalog.data.sources.map(item =>
            <button key={item.id} type="button" className={`dataset-source ${selected === item.id ? 'active' : ''}`}
              aria-pressed={selected === item.id} onClick={() => setSelected(item.id)}>
              <strong>{names[item.id]}</strong><span>{uses[item.id]}</span>
              <small>{item.status === 'processed' ? 'Validated and processed' : 'Awaiting local processing'}</small>
            </button>)}</div>
        </section>
        {source && <section className="panel dataset-detail" aria-label={`${names[source.id]} inspection`}>
          <div className="panel-heading"><div><p className="eyebrow">{uses[source.id]}</p>
            <h2>{names[source.id]}</h2></div>
            {source.status === 'processed' && <button className="button button-outline" type="button"
              onClick={() => void exportSummary()}>Export summary CSV</button>}</div>
          <dl className="dataset-facts">
            <div><dt>Processing</dt><dd>{source.status === 'processed' ? 'Complete' : 'Not run'}</dd></div>
            <div><dt>File integrity</dt><dd>{source.validation === 'manifest_checksums_matched_at_processing'
              ? `${source.provenance.files} files matched at processing` : 'Not validated'}</dd></div>
            <div><dt>Processed rows</dt><dd>{source.processed?.rows.toLocaleString() ?? 'Not available'}</dd></div>
            <div><dt>Period</dt><dd>{source.processed?.date_range.join(' to ') ?? 'Not available'}</dd></div>
            <div><dt>Parquet size</dt><dd>{source.processed ? `${(source.processed.bytes / 1024).toFixed(1)} KiB` : 'Not available'}</dd></div>
            <div><dt>Source version</dt><dd>{source.provenance.version ?? 'Not pinned in source manifest'}</dd></div>
          </dl>
          {source.quality && <div className="dataset-eda"><h3>Data quality</h3>
            <dl className="dataset-facts">{Object.entries(source.quality).map(([key, value]) =>
              <div key={key}><dt>{qualityLabels[key] ?? key}</dt><dd>{value.toLocaleString()}</dd></div>)}</dl>
          </div>}
          {source.processed?.split && <p className="muted">Chronological boundaries: training to {source.processed.split.train_end},
            validation to {source.processed.split.validation_end}, test to {source.processed.split.test_end}.</p>}
          {source.exploratory?.last_30_observed_dates.length ? <div className="dataset-eda">
            <h3>Observed trend</h3><p className="muted">{source.exploratory.measure}; latest 30 observed dates in the bounded research subset.</p>
            <Trend points={source.exploratory.last_30_observed_dates} measure={source.exploratory.measure} />
          </div> : <p className="muted">Run the local Phase 06 pipeline to create validated summaries and exploratory views.</p>}
          {downloadError && <p className="form-error" role="alert">{downloadError}</p>}
        </section>}
      </div>
    </>}
  </>
}
