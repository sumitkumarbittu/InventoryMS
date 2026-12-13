import { useState } from 'react'
import type { FormEvent } from 'react'
import { useQuery } from '@tanstack/react-query'
import { apiGet } from '../api/client'
import { helpFor } from '../context-help'
import { useAuth } from '../auth-context'
import { display } from './operation-config'
import type { Config, Field, Resource, Row } from './operation-config'

type Item = { product_id: string, quantity: string, unit_price: string }
const emptyItem = (): Item => ({ product_id: '', quantity: '1', unit_price: '' })
const localToday = () => {
  const date = new Date()
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
}

function useOptions(source: Field['source'], search = '') {
  const { session } = useAuth()
  return useQuery({
    queryKey: ['form-options', source, search, session],
    enabled: Boolean(source),
    queryFn: ({ signal }) => apiGet<Row[]>(`/api/v1/${source}?page_size=100&q=${encodeURIComponent(search)}`, signal),
    staleTime: 10_000,
  })
}

function InputField({ field, initial }: { field: Field, initial?: unknown }) {
  const [search, setSearch] = useState('')
  const options = useOptions(field.source, search)
  const common = { name: field.key, id: `field-${field.key}`, required: field.required, 'data-help': helpFor(field.label) }
  const value = initial === null || initial === undefined ? '' : String(initial)
  const [selected, setSelected] = useState(value)
  const choice = field.source
    ? options.data?.map(row => ({ value: String(row[`${field.source!.slice(0, -1)}_id`]),
      label: display(row.name) })) ?? []
    : field.options?.map(option => ({ value: option, label: option })) ?? []
  return <div className="form-field">{field.source && (search || (options.data?.length ?? 0) >= 20) && <label htmlFor={`find-${field.key}`}>
    Find {field.label.toLowerCase()}<input id={`find-${field.key}`} type="search" value={search}
      maxLength={100} onChange={event => setSearch(event.target.value)} /></label>}
    <label htmlFor={common.id}><span>{field.label}</span></label>
    {field.kind === 'select' ? <select {...common} value={selected} onChange={event => setSelected(event.target.value)}>
      <option value="">{field.required ? `Choose ${field.label.toLowerCase()}` : 'None'}</option>
      {selected && !choice.some(option => option.value === selected) && <option value={selected}>{field.source ? `Record #${selected}` : selected}</option>}
      {choice.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
    </select> : field.kind === 'textarea' ? <textarea {...common} defaultValue={value} rows={3} />
      : <input {...common} type={field.kind === 'number' ? 'number' : field.kind === 'date' ? 'date' : 'text'}
        step={field.kind === 'number' ? 'any' : undefined} min={field.kind === 'number' ? '0' : undefined}
        defaultValue={value} />}
    {field.source && options.isPending && <small>Loading choices…</small>}
    {field.source && options.isError && <small role="alert">Could not load choices.</small>}
  </div>
}

function ItemLine({ item, index, type, update, remove }: {
  item: Item, index: number, type: Resource,
  update: (index: number, values: Partial<Item>) => void, remove: (index: number) => void,
}) {
  const [search, setSearch] = useState('')
  const [selectedLabel, setSelectedLabel] = useState('')
  const options = useOptions('products', search)
  return <div className="line-item">
    {(search || (options.data?.length ?? 0) >= 20) && <label>Find product<input type="search" value={search} maxLength={100}
      onChange={event => setSearch(event.target.value)} /></label>}
    <div className="form-field"><label htmlFor={`item-product-${index}`}>Product</label><select id={`item-product-${index}`} value={item.product_id} required onChange={event => {
      setSelectedLabel(event.target.selectedOptions[0]?.textContent ?? '')
      const row = options.data?.find(option => String(option.product_id) === event.target.value)
      update(index, { product_id: event.target.value, unit_price: row ? String(row.unit_price ?? '') : '' })
    }}>
      <option value="">Choose product</option>
      {item.product_id && !options.data?.some(row => String(row.product_id) === item.product_id) &&
        <option value={item.product_id}>{selectedLabel || `Product #${item.product_id}`}</option>}
      {options.data?.map(row => <option key={String(row.product_id)} value={String(row.product_id)}>
        {display(row.name)}</option>)}
    </select></div>
    <label>Quantity<input type="number" min="1" step="1" required value={item.quantity}
      onChange={event => update(index, { quantity: event.target.value })} /></label>
    <label>Unit price<input type="number" min="0" step="any" required={type === 'orders'}
      value={item.unit_price} onChange={event => update(index, { unit_price: event.target.value })} /></label>
    <button className="text-button" type="button" onClick={() => remove(index)}
      aria-label={`Remove item ${index + 1}`}>Remove</button>
    {options.isError && <p role="alert">Could not load products.</p>}
  </div>
}

function Items({ type, items, setItems }: { type: Resource, items: Item[], setItems: (items: Item[]) => void }) {
  function update(index: number, values: Partial<Item>) {
    setItems(items.map((item, at) => at === index ? { ...item, ...values } : item))
  }
  return <fieldset className="line-items"><legend>Line items</legend>
    {items.map((item, index) => <ItemLine key={index} item={item} index={index} type={type}
      update={update} remove={at => setItems(items.filter((_, position) => position !== at))} />)}
    <button className="button button-outline" type="button" onClick={() => setItems([...items, emptyItem()])}>
      Add item</button>
  </fieldset>
}

export function OperationForm({ resource, config, initial, preset, onSave, onCancel }: {
  resource: Resource, config: Config, initial?: Row, preset?: { data: Row, items?: Row[] },
  onSave: (values: Record<string, unknown>) => Promise<void>, onCancel: () => void,
}) {
  const [items, setItems] = useState<Item[]>(() => preset?.items?.length
    ? preset.items.map(item => ({ product_id: String(item.product_id), quantity: String(item.quantity),
      unit_price: String(item.unit_price ?? '') }))
    : resource === 'orders' || resource === 'shipments' ? [emptyItem()] : [])
  const [orderType, setOrderType] = useState(String(preset?.data.order_type ?? 'purchase'))
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const values: Record<string, unknown> = {}
    for (const field of config.fields) {
      const raw = String(form.get(field.key) ?? '').trim()
      if (raw) values[field.key] = field.kind === 'number' || field.source ? Number(raw) : raw
      else if (initial && !field.required) values[field.key] = null
    }
    if (resource === 'orders' || resource === 'shipments') {
      const parsed = items.map(item => ({ product_id: Number(item.product_id), quantity: Number(item.quantity),
        ...(item.unit_price ? { unit_price: Number(item.unit_price) } : {}) }))
      const body = resource === 'orders' ? { order: values, items: parsed } : { shipment: values, items: parsed }
      setPending(true)
      try { await onSave(body); setError(null) } catch (cause) {
        setError(cause instanceof Error ? cause.message : 'Could not save.')
      } finally { setPending(false) }
      return
    }
    setPending(true)
    try { await onSave(values); setError(null) } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not save.')
    } finally { setPending(false) }
  }

  const primary = config.fields.filter(field => field.required ||
    (resource === 'products' && ['sku', 'category', 'vendor_id'].includes(field.key)) ||
    (resource === 'vendors' && ['email', 'phone'].includes(field.key)) ||
    (resource === 'shipments' && ['vendor_id', 'shipment_date'].includes(field.key)))
  const optional = config.fields.filter(field => !primary.includes(field))
  function renderField(field: Field) {
      if (resource === 'orders' && field.key === 'vendor_id' && orderType === 'sale') return null
      if (resource === 'orders' && field.key === 'customer_name' && orderType === 'purchase') return null
      if (resource === 'orders' && field.key === 'order_type') return <label className="form-field" key={field.key}>
        <span>Order type</span><select name="order_type" value={orderType}
          onChange={event => setOrderType(event.target.value)}>
          <option value="purchase">Purchase</option><option value="sale">Sale</option>
        </select></label>
      return <InputField key={field.key} field={field}
        initial={initial?.[field.key] ?? preset?.data[field.key] ??
          (field.key === 'order_date' || field.key === 'shipment_date' ? localToday()
            : field.key === 'type' ? 'inbound' : undefined)} />
  }
  return <form className="operation-form" onSubmit={event => { void submit(event) }}>
    <div className="form-grid">{primary.map(renderField)}</div>
    {(resource === 'orders' || resource === 'shipments') && <Items type={resource} items={items} setItems={setItems} />}
    {optional.length > 0 && <details className="optional-fields"><summary>More details</summary>
      <div className="form-grid">{optional.map(renderField)}</div></details>}
    {error && <p role="alert" className="form-error">{error}</p>}
    <div className="form-actions"><button className="button button-outline" type="button" onClick={onCancel}>Cancel</button>
      <button className="button button-primary" type="submit" disabled={pending}>{pending ? 'Saving…' : 'Save'}</button></div>
  </form>
}
