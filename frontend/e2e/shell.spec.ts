import { expect, test } from '@playwright/test'
import { mkdirSync } from 'node:fs'

const fixtureToken = 'phase04-browser-fixture'
const writerToken = 'phase04-writer-fixture'

async function installFixture(page: import('@playwright/test').Page, sessionLifetime = () => 0) {
  let role: 'reader' | 'writer' | null = null
  let expiresAt: string | null = null
  await page.route('**/api/v1/**', async route => {
    const url = new URL(route.request().url())
    const path = url.pathname
    if (path === '/api/v1/ready') {
      await route.fulfill({ json: { service: 'inventory-api', status: 'ready', database: 'connected' } })
      return
    }
    if (path === '/api/v1/login') {
      const { user_id, password } = route.request().postDataJSON()
      if (user_id === 'fixture-reader' && password === fixtureToken) role = 'reader'
      else if (user_id === 'fixture-writer' && password === writerToken) role = 'writer'
      else {
        await route.fulfill({ status: 401, json: { success: false, error: 'Invalid user ID or password' } })
        return
      }
      const lifetime = sessionLifetime()
      expiresAt = lifetime ? new Date(Date.now() + lifetime).toISOString() : null
    }
    if (!role || (expiresAt && Date.parse(expiresAt) <= Date.now())) {
      await route.fulfill({ status: 401, json: { success: false, error: 'Sign in to continue' } })
      return
    }
    if (path === '/api/v1/session' || path === '/api/v1/login') {
      await route.fulfill({ json: { success: true, data: {
        subject: `test-${role}`, role, can_write: role === 'writer', expires_at: expiresAt,
      } } })
      return
    }
    if (path === '/api/v1/logout') {
      role = null
      await route.fulfill({ json: { success: true } })
      return
    }
    if (path === '/api/v1/products') {
      const products = [
        { product_id: 1, name: 'Fixture Widget', sku: 'FIX-1', category: 'Fixture',
          unit_price: '12.50', stock_by_warehouse: 'Fixture North:8' },
        { product_id: 2, name: 'Fixture Cable', sku: 'FIX-2', category: 'Fixture',
          unit_price: '4.00', stock_by_warehouse: 'Fixture North:5' },
      ]
      const search = (url.searchParams.get('q') ?? '').toLowerCase()
      const filtered = products.filter(product => [product.name, product.sku, product.category]
        .some(value => value.toLowerCase().includes(search)))
      await route.fulfill({ json: { success: true, data: filtered,
        meta: { page: 1, page_size: 10, total: filtered.length, pages: 1, filters: ['Fixture'] } } })
      return
    }
    if (path === '/api/v1/products/1') {
      await route.fulfill({ json: { success: true, data: { product_id: 1, name: 'Fixture Widget', sku: 'FIX-1' } } })
      return
    }
    if (path === '/api/v1/analytics/dashboard') {
      await route.fulfill({ json: { success: true, data: {
        summary_metrics: { total_inventory_value: '1200', total_products: 2,
          low_stock_count: 1, critical_warehouses: 0, avg_warehouse_utilization: '45' },
        top_products: [{ product_id: 1, product_name: 'Fixture Widget', total_revenue: '230', total_quantity_sold: 23 }],
        low_stock_alerts: [{ product_id: 2, name: 'Fixture Cable', warehouse_name: 'Fixture North',
          current_stock: 5, reorder_point: 10, alert_level: 'Low' }],
      } } })
      return
    }
    await route.fulfill({ json: { success: true, data: [],
      meta: { page: 1, page_size: 10, total: 0, pages: 1, filters: [] } } })
  })
}

async function signIn(page: import('@playwright/test').Page) {
  await page.goto('/')
  await page.getByLabel('User ID').fill('fixture-reader')
  await page.getByLabel('Password').fill(fixtureToken)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'Overview' })).toBeVisible()
}

test('password login, real route navigation, search, and logout', async ({ page }) => {
  await installFixture(page)
  await signIn(page)
  await expect(page.getByText('Fixture Widget').first()).toBeVisible()
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Products' }).click()
  await expect(page.getByRole('heading', { name: 'Products', exact: true })).toBeVisible()
  await expect(page.getByRole('row')).toHaveCount(3)
  await page.getByRole('searchbox', { name: 'Search products' }).fill('cable')
  await expect(page.getByRole('row')).toHaveCount(2)
  await expect(page.getByRole('cell', { name: 'Fixture Cable' })).toBeVisible()
  expect(await page.evaluate(() => JSON.stringify(localStorage))).not.toContain(fixtureToken)
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible()
})

test('sign-in distinguishes database failure and offers a connection retry', async ({ page }) => {
  await installFixture(page)
  let available = false
  await page.route('**/api/v1/ready', async route => {
    await route.fulfill(available
      ? { json: { database: 'connected' } }
      : { status: 503, json: { success: false, error: 'Database is not configured' } })
  })
  await page.goto('/')
  await expect(page.getByRole('status')).toContainText('Database unavailable')
  available = true
  await page.getByRole('button', { name: 'Retry connection' }).click()
  await expect(page.getByRole('status')).toContainText('Database connected')
})

test('invalid password leaves the workspace locked', async ({ page }) => {
  await installFixture(page)
  await page.goto('/')
  await page.getByLabel('User ID').fill('fixture-reader')
  await page.getByLabel('Password').fill('invalid-fixture')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('alert')).toHaveText('Invalid user ID or password')
  await expect(page.getByRole('navigation', { name: 'Main navigation' })).toHaveCount(0)
})

test('expired session and rejected credential close the workspace', async ({ page }) => {
  let expiring = true
  await installFixture(page, () => expiring ? 1500 : 0)
  await signIn(page)
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible({ timeout: 5000 })
  expiring = false
  await signIn(page)
  await page.route('**/api/v1/products*', async route => {
    await route.fulfill({ status: 401, json: { success: false, error: 'Invalid bearer token' } })
  })
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Products' }).click()
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible()
})

test('mobile menu, keyboard skip link, and dark theme', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await installFixture(page)
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Sign in', exact: true })).toBeVisible()
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: 'Skip to content' })).toBeFocused()
  await page.getByLabel('User ID').fill('fixture-reader')
  await page.getByLabel('Password').fill(fixtureToken)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('navigation', { name: 'Main navigation' })).toHaveCount(0)
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await expect(page.getByRole('navigation', { name: 'Main navigation' })).toBeVisible()
  await expect(page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Overview' })).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('button', { name: 'Open navigation' })).toBeFocused()
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await page.getByRole('link', { name: 'Warehouses' }).click()
  await expect(page.getByRole('heading', { name: 'Warehouses', exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Switch to dark theme' }).click()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})

test('reader sees no write controls and writer can open creation form', async ({ page }) => {
  await installFixture(page)
  await signIn(page)
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Products' }).click()
  await expect(page.locator('.access-note')).toBeVisible()
  await expect(page.getByRole('button', { name: 'New product' })).toHaveCount(0)
  await page.getByRole('button', { name: 'View' }).first().click()
  await expect(page.getByRole('button', { name: 'Edit' })).toHaveCount(0)
  await page.getByRole('button', { name: 'Sign out' }).click()
  await page.getByLabel('User ID').fill('fixture-writer')
  await page.getByLabel('Password').fill(writerToken)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Products' }).click()
  await expect(page.getByRole('button', { name: 'New product' })).toBeVisible()
  await page.getByRole('button', { name: 'New product' }).click()
  await expect(page.getByRole('heading', { name: 'New product' })).toBeVisible()
})

test('sign-in honors saved dark theme', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Switch to dark theme' }).click()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  await page.reload()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  await expect(page.getByRole('button', { name: 'Switch to light theme' })).toBeVisible()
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


test('context help explains metrics on hover and keyboard focus without trapping clicks', async ({ page }) => {
  await installFixture(page)
  await signIn(page)
  const metric = page.locator('.metric-card').filter({ hasText: 'Inventory at cost' })
  await metric.getByText('Inventory at cost', { exact: true }).hover()
  await expect(page.getByRole('tooltip')).toContainText('total cost of stock on hand')
  await page.keyboard.press('Escape')
  await expect(page.getByRole('tooltip')).toHaveCount(0)
  await metric.focus()
  await expect(page.getByRole('tooltip')).toContainText('recorded unit costs')
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page.getByRole('heading', { name: 'Sign in', exact: true })).toBeVisible()
})
