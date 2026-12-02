import { useState } from 'react'
import type { FormEvent } from 'react'
import { useQuery } from '@tanstack/react-query'
import { apiGet } from '../api/client'
import { useAuth } from '../auth-context'
import { display } from './operation-config'
import type { Config, Field, Resource, Row } from './operation-config'

type Item = { product_id: string, quantity: string, unit_price: string }
const emptyItem = (): Item => ({ product_id: '', quantity: '1', unit_price: '' })
const localToday = () => {
  const date = new Date()
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
}

function useOptions(source: Field['source']) {
  const { token, session } = useAuth()
  return useQuery({
    queryKey: ['form-options', source, session],
    enabled: Boolean(source),
    queryFn: ({ signal }) => apiGet<Row[]>(`/api/v1/${source}`, token ?? '', signal),
    staleTime: 10_000,
  })
}

function InputField({ field, initial }: { field: Field, initial?: unknown }) {
  const options = useOptions(field.source)
  const common = { name: field.key, id: `field-${field.key}`, required: field.required }
  const value = initial === null || initial === undefined ? '' : String(initial)
  const choice = field.source
    ? options.data?.map(row => ({ value: String(row[`${field.source!.slice(0, -1)}_id`]),
      label: display(row.name) })) ?? []
    : field.options?.map(option => ({ value: option, label: option })) ?? []
  return <label className="form-field" htmlFor={common.id}><span>{field.label}</span>
    {field.kind === 'select' ? <select {...common} defaultValue={value}>
      <option value="">{field.required ? `Choose ${field.label.toLowerCase()}` : 'None'}</option>
      {choice.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
    </select> : field.kind === 'textarea' ? <textarea {...common} defaultValue={value} rows={3} />
      : <input {...common} type={field.kind === 'number' ? 'number' : field.kind === 'date' ? 'date' : 'text'}
        step={field.kind === 'number' ? 'any' : undefined} min={field.kind === 'number' ? '0' : undefined}
        defaultValue={value} />}
    {field.source && options.isPending && <small>Loading choices…</small>}
    {field.source && options.isError && <small role="alert">Could not load choices.</small>}
  </label>
}

function Items({ type, items, setItems }: { type: Resource, items: Item[], setItems: (items: Item[]) => void }) {
  const options = useOptions('products')
  function update(index: number, key: keyof Item, value: string) {
    setItems(items.map((item, at) => at === index ? { ...item, [key]: value } : item))
  }
  return <fieldset className="line-items"><legend>Line items</legend>
    {items.map((item, index) => <div className="line-item" key={index}>
      <label>Product<select value={item.product_id} required onChange={event => update(index, 'product_id', event.target.value)}>
        <option value="">Choose product</option>
        {options.data?.map(row => <option key={String(row.product_id)} value={String(row.product_id)}>
          {display(row.name)}</option>)}
      </select></label>
      <label>Quantity<input type="number" min="1" step="1" required value={item.quantity}
        onChange={event => update(index, 'quantity', event.target.value)} /></label>
      <label>Unit price<input type="number" min="0" step="any" required={type === 'orders'}
        value={item.unit_price} onChange={event => update(index, 'unit_price', event.target.value)} /></label>
      <button className="text-button" type="button" onClick={() => setItems(items.filter((_, at) => at !== index))}
        aria-label={`Remove item ${index + 1}`}>Remove</button>
    </div>)}
    {options.isError && <p role="alert">Could not load products.</p>}
    <button className="button button-outline" type="button" onClick={() => setItems([...items, emptyItem()])}>
      Add item</button>
  </fieldset>
}

export function OperationForm({ resource, config, initial, onSave, onCancel }: {
  resource: Resource, config: Config, initial?: Row,
  onSave: (values: Record<string, unknown>) => Promise<void>, onCancel: () => void,
}) {
  const [items, setItems] = useState<Item[]>(resource === 'orders' || resource === 'shipments' ? [emptyItem()] : [])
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

  return <form className="operation-form" onSubmit={event => { void submit(event) }}>
    <div className="form-grid">{config.fields.map(field => <InputField key={field.key} field={field}
      initial={initial?.[field.key] ?? (field.key === 'order_date' ? localToday() : undefined)} />)}</div>
    {(resource === 'orders' || resource === 'shipments') && <Items type={resource} items={items} setItems={setItems} />}
    {error && <p role="alert" className="form-error">{error}</p>}
    <div className="form-actions"><button className="button button-outline" type="button" onClick={onCancel}>Cancel</button>
      <button className="button button-primary" type="submit" disabled={pending}>{pending ? 'Saving…' : 'Save'}</button></div>
  </form>
}
