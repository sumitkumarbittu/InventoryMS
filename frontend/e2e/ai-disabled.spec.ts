import { expect, test } from '@playwright/test'

const reader = process.env.IMS_E2E_READER_TOKEN
const writer = process.env.IMS_E2E_WRITER_TOKEN
if (!reader || !writer) throw new Error('Individual browser identities required')

test('reader uses predictive and research workspaces while AI remains disabled', async ({ page, request }) => {
  await page.goto('/')
  await page.getByLabel('User ID').fill('browser-reader')
  await page.getByLabel('Password').fill(reader)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Demand Forecasts' }).click()
  await expect(page.getByRole('heading', { name: 'Demand Forecasts' })).toBeVisible()
  await page.getByRole('link', { name: 'Training data' }).click()
  await page.getByRole('link', { name: 'View historical policy comparison' }).click()
  await expect(page.getByRole('region', { name: 'Policy comparison', exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: /Explain forecast|AI action|Approve order/ })).toHaveCount(0)
  const capability = await request.get('http://127.0.0.1:8105/api/v1/ai/capabilities?context=predictive', {
    headers: { Authorization: `Bearer ${reader}` },
  })
  expect(capability.status()).toBe(200)
  expect((await capability.json()).data).toMatchObject({ provider_state: 'disabled',
    actions: [{ action_id: 'explain_forecast', available: false, reason: 'provider_not_configured' }] })
  const write = await request.get('http://127.0.0.1:8105/api/v1/ai/capabilities?context=replenishment', {
    headers: { Authorization: `Bearer ${reader}` },
  })
  expect((await write.json()).data.actions).toEqual([])
  expect((await request.get('http://127.0.0.1:8105/api/v1/ai/health')).status()).toBe(401)
})

test('writer receives no enabled write action or autonomous order control', async ({ page, request }) => {
  await page.goto('/')
  await page.getByLabel('User ID').fill('browser-writer')
  await page.getByLabel('Password').fill(writer)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Demand Forecasts' }).click()
  await expect(page.getByText('No orders are placed.')).toBeVisible()
  await expect(page.getByRole('button', { name: /AI action|Place order automatically/ })).toHaveCount(0)
  const capability = await request.get('http://127.0.0.1:8105/api/v1/ai/capabilities?context=replenishment', {
    headers: { Authorization: `Bearer ${writer}` },
  })
  expect((await capability.json()).data.actions).toEqual([{ action_id: 'review_replenishment_draft',
    kind: 'write', context: 'replenishment', available: false, reason: 'provider_not_configured' }])
  const unavailable = await request.post('http://127.0.0.1:8105/api/v1/ai/actions/review_replenishment_draft', {
    headers: { Authorization: `Bearer ${writer}` }, data: { quantity: 10 },
  })
  expect(unavailable.status()).toBe(404)
})
