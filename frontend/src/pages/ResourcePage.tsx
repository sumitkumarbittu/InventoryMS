import { useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { ApiError, apiGet, apiGetEnvelope, apiRequest } from '../api/client'
import { useAuth } from '../auth-context'
import { OperationForm } from './OperationForm'
import { display, resources } from './operation-config'
import type { Resource, Row } from './operation-config'

const PAGE_SIZE = 10
type Detail = { data: Row, items?: Row[], performance?: Row }

function exportCsv(rows: Row[], columns: readonly { key: string, label: string }[], filename: string) {
  function safe(value: unknown) {
    const raw = value === null || value === undefined ? '' : String(value)
    const guarded = /^[\s]*[=+\-@]/.test(raw) ? `'${raw}` : raw
    return `"${guarded.replaceAll('"', '""')}"`
  }
  const csv = [columns.map(column => safe(column.label)).join(','),
    ...rows.map(row => columns.map(column => safe(row[column.key])).join(','))].join('\r\n')
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = `${filename}.csv`
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 0)
}

function StockForm({ product, onSave, onCancel }: {
  product: Row, onSave: (body: Record<string, unknown>) => Promise<void>, onCancel: () => void,
}) {
  const { token, session } = useAuth()
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const warehouses = useQuery({ queryKey: ['stock-warehouses', session],
    queryFn: ({ signal }) => apiGet<Row[]>('/api/v1/warehouses', token ?? '', signal) })
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setPending(true)
    try {
      await onSave({ warehouse_id: Number(form.get('warehouse_id')),
        quantity: Number(form.get('quantity')), operation: String(form.get('operation')),
        reason: String(form.get('reason') ?? '').trim() || 'manual adjustment' })
      setError(null)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not adjust stock.')
    } finally { setPending(false) }
  }
  return <form className="operation-form" onSubmit={event => { void submit(event) }}>
    <p>Adjust stock for <strong>{display(product.name)}</strong>. Changes enter the stock ledger.</p>
    <div className="form-grid"><label className="form-field">Warehouse<select name="warehouse_id" required defaultValue="">
      <option value="">Choose warehouse</option>
      {warehouses.data?.map(row => <option key={String(row.warehouse_id)} value={String(row.warehouse_id)}>
        {display(row.name)}</option>)}</select></label>
      <label className="form-field">Operation<select name="operation"><option value="add">Add</option>
        <option value="subtract">Subtract</option></select></label>
      <label className="form-field">Quantity<input name="quantity" type="number" min="1" step="1" required /></label>
      <label className="form-field">Reason<input name="reason" defaultValue="manual adjustment" required /></label></div>
    {warehouses.isError && <p role="alert">Could not load warehouses.</p>}
    {error && <p role="alert" className="form-error">{error}</p>}
    <div className="form-actions"><button className="button button-outline" type="button" onClick={onCancel}>Cancel</button>
      <button className="button button-primary" disabled={pending || warehouses.isPending} type="submit">
        {pending ? 'Saving…' : 'Apply adjustment'}</button></div>
  </form>
}

export function ResourcePage({ resource }: { resource: Resource }) {
  const config = resources[resource]
  const { token, session } = useAuth()
  const queryClient = useQueryClient()
  const [params, setParams] = useSearchParams()
  const [mode, setMode] = useState<'create' | 'edit' | 'stock' | null>(null)
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [notice, setNotice] = useState<string | null>(null)
  const [writeDenied, setWriteDenied] = useState(false)
  const [pendingDelete, setPendingDelete] = useState(false)
  const q = params.get('q') ?? ''
  const page = Math.max(1, Number(params.get('page')) || 1)
  const recordId = params.get('record')
  const list = useQuery({ queryKey: [resource, session],
    queryFn: ({ signal }) => apiGet<Row[]>(config.path, token ?? '', signal) })
  const detail = useQuery({ queryKey: [resource, recordId, session], enabled: Boolean(recordId),
    queryFn: ({ signal }) => apiGetEnvelope<Detail>(`${config.path}/${encodeURIComponent(recordId ?? '')}`, token ?? '', signal) })
  const filtered = useMemo(() => (list.data ?? []).filter(row =>
    config.columns.slice(0, 3).some(column => display(row[column.key]).toLowerCase().includes(q.toLowerCase().trim()))),
  [list.data, config, q])
  const pages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE))
  const visible = filtered.slice((Math.min(page, pages) - 1) * PAGE_SIZE, Math.min(page, pages) * PAGE_SIZE)
  const current = (list.data ?? []).find(row => String(row[config.id]) === recordId)

  function updateParams(changes: Record<string, string | null>) {
    setParams(previous => {
      const next = new URLSearchParams(previous)
      for (const [key, value] of Object.entries(changes)) {
        if (value) next.set(key, value)
        else next.delete(key)
      }
      return next
    })
  }
  async function write(path: string, method: 'POST' | 'PUT' | 'DELETE', body?: unknown) {
    try {
      await apiRequest<unknown>(path, token ?? '', method, body)
      await Promise.all([queryClient.invalidateQueries({ queryKey: [resource] }),
        queryClient.invalidateQueries({ queryKey: ['dashboard'] })])
      setMode(null)
      setNotice(`${config.singular[0].toUpperCase()}${config.singular.slice(1)} ${method === 'DELETE' ? 'deleted' : 'saved'}.`)
      setSelected(new Set())
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 403) setWriteDenied(true)
      throw cause
    }
  }
  async function removeVendor() {
    if (!recordId || !window.confirm('Delete this supplier? This cannot be undone.')) return
    setPendingDelete(true)
    try {
      await write(`${config.path}/${encodeURIComponent(recordId)}`, 'DELETE')
      updateParams({ record: null })
    } catch (cause) {
      setNotice(cause instanceof Error ? cause.message : 'Could not delete supplier.')
    } finally { setPendingDelete(false) }
  }

  return <>
    <div className="page-heading"><div><p className="eyebrow">Operations</p>
      <h1>{config.title}</h1><p className="muted">{config.description}</p></div>
      {config.create && !writeDenied && <button className="button button-primary compact" type="button"
        onClick={() => { setMode('create'); updateParams({ record: null }); setNotice(null) }}>
        New {config.singular}</button>}</div>
    {notice && <p className="action-notice" role="status">{notice}</p>}
    {writeDenied && <p className="action-notice" role="alert">Your token has read-only access. Sign in with a writer token to make changes.</p>}
    {mode && <section className="panel action-panel" aria-labelledby="action-heading">
      <h2 id="action-heading">{mode === 'stock' ? 'Adjust stock' : `${mode === 'edit' ? 'Edit' : 'New'} ${config.singular}`}</h2>
      {mode === 'stock' && current ? <StockForm product={current}
        onSave={body => write(`${config.path}/${encodeURIComponent(recordId ?? '')}/stock`, 'POST', body)}
        onCancel={() => setMode(null)} />
        : <OperationForm key={`${resource}-${mode}-${recordId}`} resource={resource} config={config}
          initial={mode === 'edit' ? detail.data?.data ?? current : undefined}
          onSave={body => write(mode === 'edit' ? `${config.path}/${encodeURIComponent(recordId ?? '')}` : config.path,
            mode === 'edit' ? 'PUT' : 'POST', body)} onCancel={() => setMode(null)} />}
    </section>}
    <section className="panel resource-panel" aria-labelledby="resource-heading">
      <div className="resource-toolbar"><div><h2 id="resource-heading">All {config.title.toLowerCase()}</h2>
        <p className="muted">{list.data ? `${filtered.length} of ${list.data.length} records` : 'Live records'}</p></div>
        <label className="search-field"><span className="sr-only">Search {config.title.toLowerCase()}</span>
          <span aria-hidden="true">⌕</span><input type="search" placeholder={`Search ${config.title.toLowerCase()}`}
            value={q} onChange={event => updateParams({ q: event.target.value, page: null })} /></label></div>
      {selected.size > 0 && <div className="bulk-bar"><span>{selected.size} selected</span>
        <button className="button button-outline" type="button" onClick={() => exportCsv(
          (list.data ?? []).filter(row => selected.has(String(row[config.id]))), config.columns, resource)}>
          Export selected CSV</button>
        <button className="text-button" type="button" onClick={() => setSelected(new Set())}>Clear selection</button></div>}
      {list.isPending && <p className="table-state" role="status">Loading {config.title.toLowerCase()}…</p>}
      {list.isError && <div className="table-state" role="alert"><p>{list.error.message}</p>
        <button className="button button-outline" type="button" onClick={() => void list.refetch()}>Try again</button></div>}
      {list.data && filtered.length === 0 && <p className="table-state">
        {q ? 'No matching records. Try another search.' : `No ${config.title.toLowerCase()} yet.`}</p>}
      {visible.length > 0 && <div className="table-scroll"><table>
        <caption className="sr-only">{config.title} from the inventory API</caption>
        <thead><tr><th scope="col"><span className="sr-only">Select</span></th>
          {config.columns.map(column => <th key={column.key} scope="col">{column.label}</th>)}
          <th scope="col">Details</th></tr></thead>
        <tbody>{visible.map(row => { const id = String(row[config.id]); return <tr key={id}>
          <td><input type="checkbox" aria-label={`Select ${config.singular} ${id}`} checked={selected.has(id)}
            onChange={event => setSelected(previous => {
              const next = new Set(previous)
              if (event.target.checked) next.add(id)
              else next.delete(id)
              return next
            })} /></td>
          {config.columns.map(column => <td key={column.key}>{display(row[column.key])}</td>)}
          <td><button className="text-button table-action" type="button"
            onClick={() => { updateParams({ record: id }); setMode(null); setNotice(null) }}>View</button></td>
        </tr> })}</tbody>
      </table></div>}
      {filtered.length > PAGE_SIZE && <nav className="pagination" aria-label={`${config.title} pages`}>
        <button type="button" disabled={page <= 1} onClick={() => updateParams({ page: String(page - 1) })}>Previous</button>
        <span>Page {Math.min(page, pages)} of {pages}</span>
        <button type="button" disabled={page >= pages} onClick={() => updateParams({ page: String(page + 1) })}>Next</button>
      </nav>}
    </section>
    {recordId && <section className="panel detail-panel" aria-labelledby="detail-heading">
      <div className="detail-heading"><h2 id="detail-heading">{config.singular[0].toUpperCase()}{config.singular.slice(1)} #{recordId}</h2>
        <button className="text-button" type="button" onClick={() => { updateParams({ record: null }); setMode(null) }}>Close</button></div>
      {detail.isPending && <p role="status">Loading detail…</p>}
      {detail.isError && <p role="alert">{detail.error.message}</p>}
      {detail.data && <dl className="detail-grid">{Object.entries(detail.data.data)
        .filter(([key]) => !key.endsWith('_id') || key === config.id)
        .map(([key, value]) => <div key={key}><dt>{key.replaceAll('_', ' ')}</dt><dd>{display(value)}</dd></div>)}</dl>}
      {detail.data?.items && <div className="detail-items"><h3>Line items</h3>
        {detail.data.items.length === 0 ? <p>No line items.</p> : <div className="table-scroll"><table>
          <caption className="sr-only">{config.title} line items</caption>
          <thead><tr><th scope="col">Product</th><th scope="col">Quantity</th><th scope="col">Unit price</th></tr></thead>
          <tbody>{detail.data.items.map((item, index) => <tr key={String(item.item_id ?? index)}>
            <td>{display(item.product_name)}</td><td>{display(item.quantity)}</td>
            <td>{display(item.unit_price)}</td></tr>)}</tbody></table></div>}</div>}
      {detail.data && !writeDenied && <div className="detail-actions">
        {config.edit && <button className="button button-outline" type="button" onClick={() => setMode('edit')}>Edit</button>}
        {resource === 'products' && <button className="button button-outline" type="button" onClick={() => setMode('stock')}>Adjust stock</button>}
        {config.remove && <button className="button button-danger" type="button" disabled={pendingDelete}
          onClick={() => { void removeVendor() }}>Delete supplier</button>}
      </div>}
    </section>}
  </>
}
