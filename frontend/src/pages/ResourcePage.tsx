import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { ApiError, apiGet, apiGetEnvelope, apiRequest } from '../api/client'
import { helpFor } from '../context-help'
import { useAuth } from '../auth-context'
import { Icon } from '../icons'
import { OperationForm } from './OperationForm'
import { display, displayField, fieldLabel, resources } from './operation-config'
import type { Resource, Row } from './operation-config'

const PAGE_SIZE = 10
type Detail = { data: Row, items?: Row[], performance?: Row }
type ListResult = { data: Row[], meta: { page: number, page_size: number, total: number, pages: number, filters: string[] } }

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
  const { session } = useAuth()
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const warehouses = useQuery({ queryKey: ['stock-warehouses', session],
    queryFn: ({ signal }) => apiGet<Row[]>('/api/v1/warehouses', signal) })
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
  const { role, session } = useAuth()
  const queryClient = useQueryClient()
  const [params, setParams] = useSearchParams()
  const draftProduct = params.get('draft_product') ?? ''
  const draftQuantity = params.get('draft_quantity') ?? ''
  const hasDraft = resource === 'orders' && role === 'writer' &&
    /^[1-9]\d{0,14}$/.test(draftProduct) && /^[1-9]\d{0,8}$/.test(draftQuantity)
  const [mode, setMode] = useState<'create' | 'edit' | 'stock' | null>(hasDraft ? 'create' : null)
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [template, setTemplate] = useState<Detail>()
  const [templateBusy, setTemplateBusy] = useState(false)
  const [templateError, setTemplateError] = useState(false)
  const [notice, setNotice] = useState<string | null>(null)
  const [writeDenied, setWriteDenied] = useState(false)
  const [pendingDelete, setPendingDelete] = useState(false)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const dialogRef = useRef<HTMLDialogElement>(null)
  const deleteButtonRef = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    if (confirmDelete && dialogRef.current && !dialogRef.current.open) {
      dialogRef.current.showModal()
      dialogRef.current.querySelector<HTMLButtonElement>('button')?.focus()
    }
  }, [confirmDelete])
  function closeConfirmation() {
    setConfirmDelete(false)
    requestAnimationFrame(() => deleteButtonRef.current?.focus())
  }
  const q = params.get('q') ?? ''
  const page = Math.max(1, Number(params.get('page')) || 1)
  const recordId = params.get('record')
  const sort = params.get('sort') ?? 'asc'
  const sortBy = params.get('sort_by') ?? config.columns[0].key
  const filter = params.get('filter') ?? ''
  const filterField = resource === 'products' ? 'category'
    : resource === 'orders' || resource === 'shipments' ? 'status' : null
  const listParams = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE),
    q: q.slice(0, 100), sort_by: sortBy, direction: sort, filter })
  const list = useQuery({ queryKey: [resource, session, page, q, sortBy, sort, filter],
    queryFn: ({ signal }) => apiGetEnvelope<ListResult>(`${config.path}?${listParams}`, signal) })
  const detail = useQuery({ queryKey: [resource, recordId, session], enabled: Boolean(recordId),
    queryFn: ({ signal }) => apiGetEnvelope<Detail>(`${config.path}/${encodeURIComponent(recordId ?? '')}`, signal) })
  const draft = useQuery({ queryKey: ['order-draft-product', draftProduct, session],
    enabled: hasDraft && mode === 'create',
    queryFn: ({ signal }) => apiGet<Row>(`/api/v1/products/${draftProduct}`, signal) })
  const draftTemplate = hasDraft && draft.data ? {
    data: { vendor_id: draft.data.vendor_id, order_type: 'purchase' },
    items: [{ product_id: draftProduct, quantity: draftQuantity, unit_price: draft.data.unit_cost ?? draft.data.unit_price }],
  } : undefined
  const recent = useQuery({ queryKey: [resource, 'recent', session], enabled: mode === 'create' && !hasDraft,
    queryFn: ({ signal }) => apiGet<Row[]>(`${config.path}?page_size=1&sort_by=${config.id}&direction=desc`, signal) })
  async function applyRecent() {
    const record = recent.data?.[0]
    if (!record) return
    setTemplateBusy(true)
    setTemplateError(false)
    try {
      const source = await apiGetEnvelope<Detail>(`${config.path}/${encodeURIComponent(String(record[config.id]))}`)
      const data = Object.fromEntries(Object.entries(source.data).filter(([key]) =>
        !['name', 'sku', 'tracking_number', 'order_date', 'shipment_date', 'expected_delivery'].includes(key)))
      setTemplate({ data, items: source.items })
    } catch {
      setTemplateError(true)
    } finally {
      setTemplateBusy(false)
    }
  }
  const filters = list.data?.meta?.filters ?? []
  const pages = list.data?.meta?.pages ?? 1
  const visible = Array.isArray(list.data?.data) ? list.data.data : []
  const current = visible.find(row => String(row[config.id]) === recordId) ?? detail.data?.data

  function updateParams(changes: Record<string, string | null>) {
    if (['page', 'q', 'sort_by', 'sort', 'filter'].some(key => key in changes)) setSelected(new Set())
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
      await apiRequest<unknown>(path, method, body)
      await Promise.all([queryClient.invalidateQueries({ queryKey: [resource] }),
        queryClient.invalidateQueries({ queryKey: ['dashboard'] })])
      setMode(null)
      if (hasDraft) updateParams({ draft_product: null, draft_quantity: null })
      setNotice(`${config.singular[0].toUpperCase()}${config.singular.slice(1)} ${method === 'DELETE' ? 'deleted' : 'saved'}.`)
      setSelected(new Set())
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 403) setWriteDenied(true)
      throw cause
    }
  }
  async function removeVendor() {
    if (!recordId) return
    setPendingDelete(true)
    try {
      await write(`${config.path}/${encodeURIComponent(recordId)}`, 'DELETE')
      updateParams({ record: null })
    } catch (cause) {
      setNotice(cause instanceof Error ? cause.message : 'Could not delete supplier.')
    } finally { setPendingDelete(false); setConfirmDelete(false) }
  }

  return <>
    <div className="page-heading"><div><h1>{config.title}</h1><p className="muted">{config.description}</p></div>
      {config.create && role === 'writer' && !writeDenied && <button className="button button-primary compact" type="button"
        onClick={() => { setTemplate(undefined); setTemplateError(false); setMode('create'); updateParams({ record: null }); setNotice(null) }}>
        New {config.singular}</button>}</div>
    {notice && <p className="action-notice" role="status">{notice}</p>}
    {role === 'reader' && <p className="access-note" role="status">Read-only access. An editor can add or change {config.title.toLowerCase()}.</p>}
    {writeDenied && <p className="action-notice" role="alert">Your account no longer permits edits. Sign in with a writer account to make changes.</p>}
    {mode && <section className="panel action-panel" aria-labelledby="action-heading">
      <h2 id="action-heading">{mode === 'stock' ? 'Adjust stock' : `${mode === 'edit' ? 'Edit' : 'New'} ${config.singular}`}</h2>
      {mode === 'create' && recent.data?.length === 1 && <div className="template-bar">
        <button type="button" className="button button-outline" disabled={templateBusy || !!template}
          onClick={() => void applyRecent()}>{templateBusy ? 'Loading…' : 'Use most recent record'}</button>
        {template && <span role="status">Details copied. Review before saving.</span>}
        {templateError && <span role="alert">Could not load the recent record. You can still start from scratch.</span>}
      </div>}
      {mode === 'create' && hasDraft && draft.isPending ? <p role="status">Preparing your order draft…</p>
        : mode === 'create' && hasDraft && draft.isError ? <p role="alert">Could not load the product for this draft.</p>
        : mode === 'stock' && current ? <StockForm product={current}
        onSave={body => write(`${config.path}/${encodeURIComponent(recordId ?? '')}/stock`, 'POST', body)}
        onCancel={() => setMode(null)} />
        : <OperationForm key={`${resource}-${mode}-${mode === 'edit' ? recordId : ''}-${template ? 'recent' : 'blank'}`} resource={resource} config={config}
          initial={mode === 'edit' ? detail.data?.data ?? current : undefined} preset={mode === 'create' ? template ?? draftTemplate : undefined}
          onSave={body => write(mode === 'edit' ? `${config.path}/${encodeURIComponent(recordId ?? '')}` : config.path,
            mode === 'edit' ? 'PUT' : 'POST', body)} onCancel={() => {
              setMode(null)
              if (hasDraft) updateParams({ draft_product: null, draft_quantity: null })
            }} />}
    </section>}
    <section className="panel resource-panel" aria-labelledby="resource-heading">
      <div className="resource-toolbar"><div><h2 id="resource-heading">All {config.title.toLowerCase()}</h2>
        <p className="muted">{list.data?.meta ? `${list.data.meta.total} records` : 'Live records'}</p></div>
        <div className="table-controls"><label className="search-field"><span className="sr-only">Search {config.title.toLowerCase()}</span>
          <Icon name="search" /><input type="search" placeholder={`Search ${config.title.toLowerCase()}`}
            value={q} maxLength={100} onChange={event => updateParams({ q: event.target.value, page: null })} /></label>
          <details className="table-filters"><summary>Filters &amp; sort</summary><div className="filter-options">
          {filterField && <label className="control-select"><span className="sr-only">Filter {config.title.toLowerCase()} by {filterField}</span>
            <select value={filter} onChange={event => updateParams({ filter: event.target.value, page: null })}>
              <option value="">All {filterField === 'category' ? 'categories' : 'statuses'}</option>
              {filters.map(value => <option key={value} value={value}>{value}</option>)}
            </select></label>}
          <label className="control-select"><span className="sr-only">Sort {config.title.toLowerCase()} by field</span>
            <select value={sortBy} onChange={event => updateParams({ sort_by: event.target.value, page: null })}>
              {config.columns.filter(column => column.key !== 'stock_by_warehouse' && column.key !== 'vendor_name' && column.key !== 'warehouse_name' && column.key !== 'item_count' && column.key !== 'product_count' && column.key !== 'utilization_percentage' && column.key !== 'type').map(column =>
                <option key={column.key} value={column.key}>{column.label}</option>)}</select></label>
          <label className="control-select"><span className="sr-only">Sort {config.title.toLowerCase()} direction</span>
            <select value={sort} onChange={event => updateParams({ sort: event.target.value, page: null })}>
              <option value="asc">Ascending</option>
              <option value="desc">Descending</option>
            </select></label></div></details></div></div>
      {selected.size > 0 && <div className="bulk-bar"><span>{selected.size} selected</span>
        <button className="button button-outline" type="button" onClick={() => exportCsv(
          visible.filter(row => selected.has(String(row[config.id]))), config.columns, resource)}>
          Export selected CSV</button>
        <button className="text-button" type="button" onClick={() => setSelected(new Set())}>Clear selection</button></div>}
      {list.isPending && <p className="table-state" role="status">Loading {config.title.toLowerCase()}…</p>}
      {list.isError && <div className="table-state" role="alert"><p>{list.error.message}</p>
        <button className="button button-outline" type="button" onClick={() => void list.refetch()}>Try again</button></div>}
      {list.data?.meta?.total === 0 && <div className="table-state empty-resource">
        <strong>{q || filter ? 'No matching records' : `No ${config.title.toLowerCase()} yet`}</strong>
        <p>{q || filter ? 'Change the search or filter to see other records.'
          : role === 'writer' ? `Create the first ${config.singular} to start this workspace.`
            : `An editor can add ${config.title.toLowerCase()}; this workspace will update automatically.`}</p>
        {(q || filter) && <button className="button button-outline" type="button"
          onClick={() => updateParams({ q: null, filter: null, page: null })}>Clear search and filter</button>}
        {!q && !filter && role === 'writer' && config.create && <button className="button button-outline" type="button"
          onClick={() => setMode('create')}>New {config.singular}</button>}
      </div>}
      {visible.length > 0 && <p className="table-hint">Use the row action to open a record.</p>}
      {visible.length > 0 && <div className="table-scroll" tabIndex={0} role="region"
        aria-label={`${config.title} table, scrollable`}><table>
        <caption className="sr-only">{config.title} from the inventory API</caption>
        <thead><tr><th scope="col"><span className="sr-only">Select</span></th>
          {config.columns.map(column => <th key={column.key} scope="col" tabIndex={0} data-help={helpFor(column.label)}>{column.label}</th>)}
          <th scope="col">Details</th></tr></thead>
        <tbody>{visible.map(row => { const id = String(row[config.id]); return <tr key={id}>
          <td><input type="checkbox" aria-label={`Select ${config.singular} ${id}`} checked={selected.has(id)}
            onChange={event => setSelected(previous => {
              const next = new Set(previous)
              if (event.target.checked) next.add(id)
              else next.delete(id)
              return next
            })} /></td>
          {config.columns.map(column => <td key={column.key}>{displayField(column.key, row[column.key])}</td>)}
          <td><button className="text-button table-action" type="button"
            onClick={() => { updateParams({ record: id }); setMode(null); setNotice(null) }}>View</button></td>
        </tr> })}</tbody>
      </table></div>}
      {visible.length > 0 && <div className="mobile-records">{visible.map(row => {
        const id = String(row[config.id])
        return <article className="mobile-record" key={id}>
          <div className="mobile-record-main"><strong>{displayField(config.columns[0].key, row[config.columns[0].key])}</strong>
            <button className="text-button" type="button" onClick={() => {
              updateParams({ record: id }); setMode(null); setNotice(null)
            }}>View details</button></div>
          <dl>{config.columns.slice(1, 4).map(column => <div key={column.key}><dt tabIndex={0} data-help={helpFor(column.label)}>{column.label}</dt>
            <dd>{displayField(column.key, row[column.key])}</dd></div>)}</dl>
          <label className="mobile-select"><input type="checkbox" checked={selected.has(id)}
            onChange={event => setSelected(previous => {
              const next = new Set(previous)
              if (event.target.checked) next.add(id)
              else next.delete(id)
              return next
            })} />Select {config.singular} {id}</label>
        </article>
      })}</div>}
      {pages > 1 && <nav className="pagination" aria-label={`${config.title} pages`}>
        <button type="button" disabled={page <= 1} onClick={() => updateParams({ page: String(page - 1) })}>Previous</button>
        <span>Page {page} of {pages}</span>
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
        .map(([key, value]) => <div key={key}><dt>{fieldLabel(key)}</dt><dd>{displayField(key, value)}</dd></div>)}</dl>}
      {detail.data?.items && <div className="detail-items"><h3>Line items</h3>
        {detail.data.items.length === 0 ? <p>No line items.</p> : <div className="table-scroll" tabIndex={0} role="region" aria-label="Record line items"><table>
          <caption className="sr-only">{config.title} line items</caption>
          <thead><tr><th scope="col">Product</th><th scope="col">Quantity</th><th scope="col">Unit price</th></tr></thead>
          <tbody>{detail.data.items.map((item, index) => <tr key={String(item.item_id ?? index)}>
            <td>{display(item.product_name)}</td><td>{display(item.quantity)}</td>
            <td>{display(item.unit_price)}</td></tr>)}</tbody></table></div>}</div>}
      {detail.data && role === 'writer' && !writeDenied && <div className="detail-actions">
        {config.edit && <button className="button button-outline" type="button" onClick={() => setMode('edit')}>Edit</button>}
        {resource === 'products' && <button className="button button-outline" type="button" onClick={() => setMode('stock')}>Adjust stock</button>}
        {config.remove && <button ref={deleteButtonRef} className="button button-danger" type="button" disabled={pendingDelete}
          onClick={() => setConfirmDelete(true)}>Delete supplier</button>}
      </div>}
    </section>}
    {confirmDelete && <dialog ref={dialogRef} className="confirm-dialog" role="alertdialog"
      onCancel={event => { event.preventDefault(); closeConfirmation() }}
      aria-modal="true" aria-labelledby="confirm-title" aria-describedby="confirm-description">
      <h2 id="confirm-title">Delete supplier?</h2>
      <p id="confirm-description">This removes the supplier record. This action cannot be undone.</p>
      <div className="form-actions"><button className="button button-outline" type="button"
        onClick={closeConfirmation}>Cancel</button>
        <button className="button button-danger" type="button" disabled={pendingDelete}
          onClick={() => { void removeVendor() }}>Delete supplier</button></div>
    </dialog>}
  </>
}
