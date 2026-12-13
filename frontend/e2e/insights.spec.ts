import { expect, test } from '@playwright/test'
import { mkdirSync } from 'node:fs'

const reader = process.env.IMS_E2E_READER_TOKEN
const writer = process.env.IMS_E2E_WRITER_TOKEN
if (!reader || !writer) throw new Error('Individual browser identities required')

test('reader sees observed supplier and currency-safe ABC values but no write action', async ({ page, request }) => {
  await page.goto('/')
  await page.getByLabel('User ID').fill('browser-reader')
  await page.getByLabel('Password').fill(reader)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Supplier & ABC Insights' }).click()
  await expect(page.getByRole('heading', { name: 'Supplier & ABC Insights' })).toBeVisible()
  const supplier = page.getByRole('region', { name: 'Supplier reliability' })
  await supplier.getByText('View delivery details').click()
  await expect(supplier.getByRole('row', { name: /Fixture supplier/ })).toContainText('100.0%')
  const abc = page.getByRole('region', { name: 'Product value classification', exact: true })
  await expect(abc).toContainText('Annual consumption cost · INR 35.00')
  await abc.getByText('View product breakdown').click()
  await expect(abc.getByRole('row', { name: /Fixture product/ })).toContainText('INR 35.00')
  await expect(page.getByRole('button', { name: 'Acknowledge' })).toHaveCount(0)
  if (process.env.IMS_VISUAL_DIR) {
    mkdirSync(process.env.IMS_VISUAL_DIR, { recursive: true })
    for (const [name, width, height] of [
      ['desktop', 1440, 900], ['laptop', 1280, 800], ['tablet', 768, 1024], ['mobile', 390, 844],
    ] as const) {
      await page.setViewportSize({ width, height })
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
      await page.screenshot({ path: `${process.env.IMS_VISUAL_DIR}/insights-${name}-light.png`, fullPage: true })
      await page.getByRole('button', { name: 'Switch to dark theme' }).click()
      await page.screenshot({ path: `${process.env.IMS_VISUAL_DIR}/insights-${name}-dark.png`, fullPage: true })
      await page.getByRole('button', { name: 'Switch to light theme' }).click()
    }
  }
  const denied = await request.post('http://127.0.0.1:8105/api/v1/alerts/evaluate', {
    headers: { Authorization: `Bearer ${reader}` }, data: { product_id: 1, warehouse_id: 1 },
  })
  expect(denied.status()).toBe(403)
  await page.setViewportSize({ width: 390, height: 844 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})

test('writer creates and manages a persistent episode through React and the real API', async ({ page, request }) => {
  const auth = { Authorization: `Bearer ${writer}` }
  await page.goto('/')
  await page.getByLabel('User ID').fill('browser-writer')
  await page.getByLabel('Password').fill(writer)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Stockout Alerts' }).click()
  const alerts = page.getByRole('region', { name: 'Stockout episodes' })
  await alerts.getByLabel('Product', { exact: true }).selectOption('1')
  await alerts.getByLabel('Warehouse', { exact: true }).selectOption('1')
  await alerts.getByRole('button', { name: 'Evaluate location' }).click()
  await expect(alerts.getByRole('status').filter({ hasText: 'New episode recorded' })).toBeVisible()
  await expect(alerts.getByRole('row', { name: /Fixture product/ })).toContainText('browser-writer')
  await alerts.getByRole('button', { name: 'Acknowledge' }).click()
  await expect(alerts.getByText('No open episodes')).toBeVisible()
  if (process.env.IMS_VISUAL_DIR) {
    mkdirSync(process.env.IMS_VISUAL_DIR, { recursive: true })
    await page.screenshot({ path: `${process.env.IMS_VISUAL_DIR}/alerts-open-empty.png`, fullPage: true })
  }
  await alerts.getByLabel('Alert status').selectOption('acknowledged')
  await expect(alerts.getByRole('button', { name: 'Resolve' })).toBeVisible()
  await alerts.getByRole('button', { name: 'Resolve' }).click()
  await expect(alerts.getByText('No acknowledged episodes')).toBeVisible()
  await alerts.getByLabel('Alert status').selectOption('resolved')
  await expect(alerts.getByRole('row', { name: /Fixture product/ })).toBeVisible()
  const audit = await request.get('http://127.0.0.1:8105/api/v1/alerts?state=resolved', { headers: auth })
  expect((await audit.json()).data.items).toHaveLength(1)
})
