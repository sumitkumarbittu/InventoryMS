import { expect, test } from '@playwright/test'
import { mkdirSync } from 'node:fs'

const reader = process.env.IMS_E2E_READER_TOKEN
const writer = process.env.IMS_E2E_WRITER_TOKEN
if (!reader || !writer) throw new Error('Individual browser identities required')

test('reader reviews measured predictive evidence across workspaces and viewports', async ({ page, request }) => {
  test.setTimeout(90_000)
  await page.goto('/')
  await page.getByLabel('User ID').fill('browser-reader')
  await page.getByLabel('Password').fill(reader)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByRole('link', { name: 'Training data', exact: true }).click()
  await page.getByText('All models and exact results', { exact: true }).click()
  await page.getByRole('link', { name: 'Inspect forecast and model evidence' }).click()
  await expect(page.getByRole('heading', { name: 'Demand Forecasts' })).toBeVisible()
  await expect(page.getByText('Observed demand: Walmart M5.')).toBeVisible()
  await expect(page.getByRole('region', { name: 'Forecast series' }).getByRole('row')).toHaveCount(25)
  await page.getByLabel('Find series').fill('FOODS_1_160')
  await expect(page.getByRole('region', { name: 'Forecast series' }).getByRole('row')).toHaveCount(2)
  await page.getByRole('button', { name: /FOODS_1_160/ }).first().click()
  await expect(page.getByRole('img', { name: /Observed and predicted daily units/ })).toBeVisible()
  await expect(page.getByText('ABC class')).toBeVisible()
  await page.getByLabel('Find series').fill('missing-series')
  await expect(page.getByText('No matching series')).toBeVisible()
  await page.getByRole('button', { name: 'Clear filters' }).click()
  await page.getByRole('tab', { name: 'Replenishment' }).click()
  await expect(page.getByRole('region', { name: 'Decision notifications' })).toContainText('No order was placed')
  await page.getByLabel('Suggested orders only').check()
  await expect(page.getByRole('region', { name: 'Replenishment decisions' }).getByRole('row')).toHaveCount(3)
  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Export decisions CSV' }).click()
  expect((await download).suggestedFilename()).toBe('predictive-decisions.csv')
  if (process.env.IMS_VISUAL_DIR) {
    mkdirSync(process.env.IMS_VISUAL_DIR, { recursive: true })
    await page.setViewportSize({ width: 1440, height: 900 })
    await page.screenshot({ path: `${process.env.IMS_VISUAL_DIR}/predictive-replenishment-desktop-light.png`, fullPage: true })
  }
  await page.getByRole('tab', { name: 'Suppliers' }).click()
  await expect(page.getByRole('region', { name: 'Supplier assumptions', exact: true })).toContainText('Unavailable · no deliveries')
  if (process.env.IMS_VISUAL_DIR) {
    await page.screenshot({ path: `${process.env.IMS_VISUAL_DIR}/predictive-suppliers-desktop-light.png`, fullPage: true })
  }
  await page.getByRole('tab', { name: 'Model and monitoring' }).click()
  await expect(page.getByText('Test results did not select the model.')).toBeVisible()
  await expect(page.getByText('No processing job is running.')).toBeVisible()
  if (process.env.IMS_VISUAL_DIR) {
    await page.screenshot({ path: `${process.env.IMS_VISUAL_DIR}/predictive-model-desktop-light.png`, fullPage: true })
  }
  await page.getByRole('tab', { name: 'Model and monitoring' }).press('ArrowRight')
  await expect(page.getByRole('tab', { name: 'Forecasts' })).toHaveAttribute('aria-selected', 'true')
  await page.getByLabel('Suggested orders only').uncheck()
  await page.getByRole('region', { name: 'Forecast series' }).getByRole('button', { name: /FOODS_1_160/ }).click()
  if (process.env.IMS_VISUAL_DIR) {
    mkdirSync(process.env.IMS_VISUAL_DIR, { recursive: true })
    for (const [name, width, height] of [
      ['desktop', 1440, 900], ['laptop', 1280, 800], ['tablet', 768, 1024], ['mobile', 390, 844],
    ] as const) {
      await page.setViewportSize({ width, height })
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
      await page.screenshot({ path: `${process.env.IMS_VISUAL_DIR}/predictive-${name}-light.png`, fullPage: true })
      await page.getByRole('button', { name: 'Switch to dark theme' }).click()
      await page.screenshot({ path: `${process.env.IMS_VISUAL_DIR}/predictive-${name}-dark.png`, fullPage: true })
      await page.getByRole('button', { name: 'Switch to light theme' }).click()
    }
  }
  await page.setViewportSize({ width: 390, height: 844 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await expect(page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Overview' })).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('button', { name: 'Open navigation' })).toBeFocused()
  const unauthorized = await request.get('http://127.0.0.1:8105/api/v1/predictive')
  expect(unauthorized.status()).toBe(401)
})

test('writer can inspect predictive research without automatic write actions', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('User ID').fill('browser-writer')
  await page.getByLabel('Password').fill(writer)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByRole('link', { name: 'Training data', exact: true }).click()
  await page.getByText('All models and exact results', { exact: true }).click()
  await page.getByRole('link', { name: 'Inspect forecast and model evidence' }).click()
  await expect(page.getByRole('heading', { name: 'Demand Forecasts' })).toBeVisible()
  await expect(page.getByText('No orders are placed.')).toBeVisible()
})

test('reader sees loading and recoverable API error states', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('User ID').fill('browser-reader')
  await page.getByLabel('Password').fill(reader)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.route('**/api/v1/predictive', async route => {
    await new Promise(resolve => setTimeout(resolve, 250))
    await route.fulfill({ status: 503, contentType: 'application/json',
      body: JSON.stringify({ success: false, error: 'Verified predictive artifacts are unavailable' }) })
  })
  await page.getByRole('link', { name: 'Training data', exact: true }).click()
  await page.getByText('All models and exact results', { exact: true }).click()
  await page.getByRole('link', { name: 'Inspect forecast and model evidence' }).click()
  await expect(page.getByRole('status', { name: '' })).toContainText('Loading verified predictive artifacts')
  await expect(page.getByRole('alert')).toContainText('Predictive evidence unavailable')
  await page.unroute('**/api/v1/predictive')
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page.getByRole('region', { name: 'Forecast series' })).toContainText('24 of 24 item series')
})
