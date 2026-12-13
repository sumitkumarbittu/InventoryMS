import { expect, test } from '@playwright/test'
import { mkdirSync } from 'node:fs'

const reader = process.env.IMS_E2E_READER_TOKEN
const writer = process.env.IMS_E2E_WRITER_TOKEN
if (!reader || !writer) throw new Error('Individual browser identities required')

test('reader inspects paired results, source evaluations and exports', async ({ page, request }) => {
  test.setTimeout(90_000)
  await page.goto('/')
  await page.getByLabel('User ID').fill('browser-reader')
  await page.getByLabel('Password').fill(reader)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByRole('link', { name: 'Training data' }).click()
  await page.getByRole('link', { name: 'View historical policy comparison' }).click()
  await expect(page.getByRole('heading', { name: 'Research' })).toBeVisible()
  await expect(page.getByText('M5 demand is observed.')).toBeVisible()
  await expect(page.getByRole('region', { name: 'Policy comparison', exact: true }).getByRole('row')).toHaveCount(3)
  await expect(page.getByRole('region', { name: 'Independent dataset evaluations' })).toContainText('FreshRetailNet-50K')
  await expect(page.getByRole('region', { name: 'Independent dataset evaluations' })).toContainText('DataCo')
  await expect(page.getByRole('region', { name: 'Independent dataset evaluations' })).toContainText('UCI Online Retail II')
  await expect(page.getByRole('img', { name: /Closing stock across 28 days/ })).toBeVisible()
  const api = await request.get('http://127.0.0.1:8105/api/v1/research', {
    headers: { Authorization: `Bearer ${reader}` },
  })
  expect(api.status()).toBe(200)
  const summary = (await api.json()).data.summary
  await expect(page.getByRole('region', { name: 'Policy comparison', exact: true })).toContainText((summary[0].fill_rate * 100).toFixed(1) + '%')
  await page.getByLabel('Test origin').selectOption('2016-01-01')
  await expect(page.getByRole('img', { name: /Closing stock across 28 days/ })).toBeVisible()
  await page.getByLabel('Item / store').selectOption({ index: 1 })
  await expect(page.getByRole('region', { name: 'Scenario inspection' }).getByRole('row')).toHaveCount(3)
  const csv = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Export comparison CSV' }).click()
  expect((await csv).suggestedFilename()).toBe('policy-comparison.csv')
  const json = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Export report JSON' }).click()
  expect((await json).suggestedFilename()).toBe('research-report.json')
  const svg = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Export comparison graph' }).click()
  expect((await svg).suggestedFilename()).toBe('policy-comparison.svg')
  if (process.env.IMS_VISUAL_DIR) {
    mkdirSync(process.env.IMS_VISUAL_DIR, { recursive: true })
    for (const [name, width, height] of [
      ['desktop', 1440, 900], ['laptop', 1280, 800], ['tablet', 768, 1024], ['mobile', 390, 844],
    ] as const) {
      await page.setViewportSize({ width, height })
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
      await page.screenshot({ path: `${process.env.IMS_VISUAL_DIR}/research-${name}-light.png`, fullPage: true })
      await page.getByRole('button', { name: 'Switch to dark theme' }).click()
      await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
      await page.waitForTimeout(200)
      await page.screenshot({ path: `${process.env.IMS_VISUAL_DIR}/research-${name}-dark.png`, fullPage: true })
      await page.getByRole('button', { name: 'Switch to light theme' }).click()
      await expect(page.locator('html')).toHaveAttribute('data-theme', 'light')
      await page.waitForTimeout(200)
    }
  }
  await page.setViewportSize({ width: 390, height: 844 })
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await expect(page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Overview' })).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('button', { name: 'Open navigation' })).toBeFocused()
  expect((await request.get('http://127.0.0.1:8105/api/v1/research')).status()).toBe(401)
})

test('writer sees research without any order action', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('User ID').fill('browser-writer')
  await page.getByLabel('Password').fill(writer)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByRole('link', { name: 'Training data' }).click()
  await page.getByRole('link', { name: 'View historical policy comparison' }).click()
  await expect(page.getByRole('heading', { name: 'Research' })).toBeVisible()
  await expect(page.getByText('No operational orders are placed.')).toBeVisible()
  await expect(page.getByRole('button', { name: /Place order|Approve order/ })).toHaveCount(0)
})

test('research errors are recoverable without fabricated values', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('User ID').fill('browser-reader')
  await page.getByLabel('Password').fill(reader)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.route('**/api/v1/research', async route => {
    await route.fulfill({ status: 503, contentType: 'application/json',
      body: JSON.stringify({ success: false, error: 'Verified research artifacts are unavailable' }) })
  })
  await page.getByRole('link', { name: 'Training data' }).click()
  await page.getByRole('link', { name: 'View historical policy comparison' }).click()
  await expect(page.getByRole('alert')).toContainText('Research evidence unavailable')
  await page.unroute('**/api/v1/research')
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page.getByRole('region', { name: 'Policy comparison', exact: true })).toBeVisible()
})
