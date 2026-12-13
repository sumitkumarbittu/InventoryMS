import { expect, test } from '@playwright/test'
import { createHash } from 'node:crypto'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'

const reader = process.env.IMS_E2E_READER_TOKEN
const writer = process.env.IMS_E2E_WRITER_TOKEN
const directory = process.env.IMS_VISUAL_DIR
if (!reader || !writer || !directory) throw new Error('Individual identities and visual output required')

const routes = [
  ['overview', 'Overview'], ['products', 'Products'], ['warehouses', 'Warehouses'],
  ['suppliers', 'Suppliers'], ['orders', 'Orders'], ['shipments', 'Shipments'],
  ['stockouts', 'Stockout Alerts'], ['predictive', 'Demand Forecasts'], ['replenishment', 'Reorder Recommendations'],
  ['insights', 'Supplier & ABC Insights'],
] as const
const viewports = [
  ['desktop', 1440, 900], ['tablet', 768, 1024], ['mobile', 390, 844],
] as const

test('capture current workspaces, forms and confirmation across themes and viewports', async ({ page }) => {
  test.setTimeout(180_000)
  mkdirSync(directory, { recursive: true })
  const files: { name: string, sha256: string }[] = []
  async function capture(name: string) {
    const file = `${directory}/${name}.png`
    await page.screenshot({ path: file, fullPage: true, animations: 'disabled' })
    files.push({ name: `${name}.png`, sha256: createHash('sha256').update(readFileSync(file)).digest('hex') })
  }
  await page.goto('/')
  await capture('signin-desktop-light')
  await page.getByRole('button', { name: 'Switch to dark theme' }).click()
  await capture('signin-desktop-dark')
  await page.getByRole('button', { name: 'Switch to light theme' }).click()
  await page.getByLabel('User ID').fill('browser-reader')
  await page.getByLabel('Password').fill(reader)
  await page.getByRole('button', { name: 'Sign in' }).click()
  for (const [route, label] of routes) {
    await page.setViewportSize({ width: 1440, height: 900 })
    await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: label }).click()
    await expect(page.getByRole('heading', {
      name: route === 'predictive' ? 'Demand Forecasts' : label, exact: true,
    })).toBeVisible()
    await page.waitForLoadState('networkidle')
    await expect(page.locator('main').getByText(/^Loading\b/i)).toHaveCount(0)
    for (const [viewport, width, height] of viewports) {
      await page.setViewportSize({ width, height })
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
        `${route}-${viewport} document overflow`).toBe(true)
      for (const theme of ['light', 'dark'] as const) {
        if (theme === 'dark') await page.getByRole('button', { name: 'Switch to dark theme' }).click()
        await capture(`${route}-${viewport}-${theme}`)
        if (theme === 'dark') await page.getByRole('button', { name: 'Switch to light theme' }).click()
      }
    }
  }
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.getByRole('button', { name: 'Sign out' }).click()
  await page.getByLabel('User ID').fill('browser-writer')
  await page.getByLabel('Password').fill(writer)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Products' }).click()
  await page.getByRole('button', { name: 'New product' }).click()
  await capture('product-form-desktop-light')
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Suppliers' }).click()
  await page.getByRole('button', { name: 'View' }).first().click()
  await page.getByRole('button', { name: 'Delete supplier' }).click()
  await capture('supplier-confirmation-desktop-light')
  writeFileSync(`${directory}/manifest.json`, JSON.stringify({ environment: 'isolated_local_synthetic',
    total: files.length, files }, null, 2) + '\n')
  console.log(`Captured ${files.length} full-resolution, checksum-listed visual states`)
})
