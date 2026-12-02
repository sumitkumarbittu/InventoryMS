import { expect, test } from '@playwright/test'
import { mkdirSync } from 'node:fs'

const fixtureToken = 'phase04-browser-fixture'

async function installFixture(page: import('@playwright/test').Page) {
  await page.route('**/api/v1/**', async route => {
    const path = new URL(route.request().url()).pathname
    if (path === '/api/v1/health') {
      await route.fulfill({ json: { service: 'inventory-api', status: 'ok', database: 'not_checked' } })
      return
    }
    if (route.request().headers().authorization !== `Bearer ${fixtureToken}`) {
      await route.fulfill({ status: 401, json: { success: false, error: 'Invalid bearer token' } })
      return
    }
    if (path === '/api/v1/products') {
      await route.fulfill({ json: { success: true, data: [
        { product_id: 1, name: 'Fixture Widget', sku: 'FIX-1', category: 'Fixture',
          unit_price: '12.50', stock_by_warehouse: 'Fixture North:8' },
        { product_id: 2, name: 'Fixture Cable', sku: 'FIX-2', category: 'Fixture',
          unit_price: '4.00', stock_by_warehouse: 'Fixture North:5' },
      ] } })
      return
    }
    if (path === '/api/v1/analytics/dashboard') {
      await route.fulfill({ json: { success: true, data: {
        summary_metrics: { total_inventory_value: '1200', total_products: 2,
          low_stock_count: 1, critical_warehouses: 0, avg_warehouse_utilization: '45' },
        top_products: [{ product_id: 1, product_name: 'Fixture Widget', total_revenue: '230' }],
        low_stock_alerts: [{ product_id: 2, name: 'Fixture Cable', warehouse_name: 'Fixture North',
          current_stock: 5, reorder_point: 10, alert_level: 'Low' }],
      } } })
      return
    }
    await route.fulfill({ json: { success: true, data: [] } })
  })
}

async function signIn(page: import('@playwright/test').Page) {
  await page.goto('/')
  await page.getByRole('textbox', { name: 'Access token' }).fill(fixtureToken)
  await page.getByRole('button', { name: 'Connect workspace' }).click()
  await expect(page.getByRole('heading', { name: 'Overview' })).toBeVisible()
}

test('token login, real route navigation, search, and logout', async ({ page }) => {
  await installFixture(page)
  await signIn(page)
  await expect(page.getByText('Fixture Widget').first()).toBeVisible()
  await page.getByRole('link', { name: 'Products', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Products', exact: true })).toBeVisible()
  await expect(page.getByRole('row')).toHaveCount(3)
  await page.getByRole('searchbox', { name: 'Search products' }).fill('cable')
  await expect(page.getByRole('row')).toHaveCount(2)
  await expect(page.getByText('Fixture Cable')).toBeVisible()
  expect(await page.evaluate(() => JSON.stringify(localStorage))).not.toContain(fixtureToken)
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page.getByRole('heading', { name: 'Inventory, in view.' })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Inventory, in view.' })).toBeVisible()
})

test('invalid token leaves the workspace locked', async ({ page }) => {
  await installFixture(page)
  await page.goto('/')
  await page.getByRole('textbox', { name: 'Access token' }).fill('invalid-fixture')
  await page.getByRole('button', { name: 'Connect workspace' }).click()
  await expect(page.getByRole('alert')).toHaveText('Invalid bearer token')
  await expect(page.getByRole('navigation', { name: 'Main navigation' })).toHaveCount(0)
})

test('mobile menu, keyboard skip link, and dark theme', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await installFixture(page)
  await page.goto('/')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: 'Skip to content' })).toBeFocused()
  await page.getByRole('textbox', { name: 'Access token' }).fill(fixtureToken)
  await page.getByRole('button', { name: 'Connect workspace' }).click()
  await expect(page.getByRole('navigation', { name: 'Main navigation' })).toHaveCount(0)
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await expect(page.getByRole('navigation', { name: 'Main navigation' })).toBeVisible()
  await page.getByRole('link', { name: 'Warehouses' }).click()
  await expect(page.getByRole('heading', { name: 'Warehouses', exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Switch to dark theme' }).click()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})

test('dashboard fits desktop, tablet, and mobile viewports', async ({ page }) => {
  await installFixture(page)
  await signIn(page)
  for (const [name, width, height] of [
    ['desktop', 1440, 900], ['tablet', 820, 1180], ['mobile', 390, 844],
  ] as const) {
    await page.setViewportSize({ width, height })
    await expect(page.getByRole('heading', { name: 'Overview' })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    if (name === 'mobile') {
      await expect.poll(async () => (await page.locator('.sidebar').boundingBox())?.x ?? 0)
        .toBeLessThan(-200)
    }
    if (process.env.IMS_VISUAL_DIR) {
      mkdirSync(process.env.IMS_VISUAL_DIR, { recursive: true })
      await page.screenshot({ path: `${process.env.IMS_VISUAL_DIR}/dashboard-${name}.png`, fullPage: true,
        animations: 'disabled' })
    }
  }
})
