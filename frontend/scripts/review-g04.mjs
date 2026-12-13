// Live G04 review. Requires an isolated local demo server and token files; never mocks data.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { chromium } from '@playwright/test'

const root = resolve(import.meta.dirname, '../..')
const base = process.env.IMS_REVIEW_URL ?? 'http://127.0.0.1:4174'
const output = resolve(root, 'engineering/evidence/phase-04/refined-review')
const reader = readFileSync(resolve(root, '.ims-dek/local-review/demo-reader-token'), 'utf8').trim()
const writer = readFileSync(resolve(root, '.ims-dek/local-review/demo-writer-token'), 'utf8').trim()
const manifest = { capturedAt: new Date().toISOString(), base, source: 'isolated local PostgreSQL synthetic fixture; live FastAPI and React; no route mocks', screenshots: [], api: [], pageErrors: [], checks: {} }
mkdirSync(output, { recursive: true })

function track(page) {
  page.on('pageerror', error => manifest.pageErrors.push(error.message))
  page.on('response', response => {
    const path = new URL(response.url()).pathname
    if (path.startsWith('/api/v1/')) manifest.api.push({ path, status: response.status() })
  })
}

async function login(page, token) {
  await page.goto(base)
  await page.getByRole('textbox', { name: 'Access token' }).fill(token)
  await page.getByRole('button', { name: 'Connect workspace' }).click()
  await page.getByRole('heading', { name: 'Overview' }).waitFor()
  await page.getByText('Synthetic demonstration data').waitFor()
  await page.getByText('Top products').waitFor()
  await page.getByText('[DEMO] Home Item 13').waitFor()
}

async function navigate(page, route, heading) {
  await page.evaluate(next => {
    history.pushState(null, '', next)
    dispatchEvent(new PopStateEvent('popstate'))
  }, `/${route}`)
  await page.getByRole('heading', { name: heading, exact: true }).waitFor()
}

async function theme(page, target) {
  const current = await page.locator('html').getAttribute('data-theme')
  if (current !== target) await page.getByRole('button', { name: `Switch to ${target} theme` }).click()
  await page.locator('html').evaluate((element, value) => {
    if (element.dataset.theme !== value) throw Error('Theme switch failed')
  }, target)
}

async function shot(page, name, viewport, fullPage = false) {
  const file = resolve(output, `${name}.png`)
  await page.screenshot({ path: file, fullPage, animations: 'disabled' })
  const bytes = readFileSync(file)
  assert.equal(bytes.subarray(0, 8).toString('hex'), '89504e470d0a1a0a')
  const pixels = { width: bytes.readUInt32BE(16), height: bytes.readUInt32BE(20) }
  if (!fullPage) assert.deepEqual(pixels, viewport)
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)
  assert.equal(overflow, false, `${name}: document overflow`)
  manifest.screenshots.push({ name, file: `engineering/evidence/phase-04/refined-review/${name}.png`, viewport, pixels, fullPage,
    route: new URL(page.url()).pathname, theme: await page.locator('html').getAttribute('data-theme'), sha256: createHash('sha256').update(bytes).digest('hex') })
}

async function contrast(page, foreground, background) {
  return page.evaluate(([frontSelector, backSelector]) => {
    const rgb = value => (value.match(/\d+(?:\.\d+)?/g) ?? []).slice(0, 3).map(Number)
    const luminance = value => {
      const [r, g, b] = rgb(value).map(channel => {
        const x = channel / 255
        return x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4
      })
      return 0.2126 * r + 0.7152 * g + 0.0722 * b
    }
    const front = getComputedStyle(document.querySelector(frontSelector)).color
    const back = getComputedStyle(document.querySelector(backSelector)).backgroundColor
    const a = luminance(front), b = luminance(back)
    return Number(((Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)).toFixed(2))
  }, [foreground, background])
}

const browser = await chromium.launch({ headless: true })
try {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 })
  const page = await context.newPage(); track(page)
  await login(page, reader)
  manifest.checks.contrast = {
    lightSecondaryOnCanvas: await contrast(page, '.page-heading .muted', 'html'),
    sidebarNavigation: await contrast(page, '.nav-item:not(.active)', '.sidebar'),
    lowStockPill: await contrast(page, '.stock-pill', '.stock-pill'),
  }
  for (const ratio of Object.values(manifest.checks.contrast)) assert.ok(ratio >= 4.5, `contrast ${ratio}`)
  assert.equal(await page.getByRole('button', { name: 'New product' }).count(), 0)
  manifest.checks.readerWriteControlsHidden = true

  const sizes = [['desktop', 1440, 900], ['laptop', 1280, 800], ['tablet', 768, 1024], ['mobile', 390, 844]]
  for (const mode of ['light', 'dark']) {
    await theme(page, mode)
    if (mode === 'dark') {
      manifest.checks.contrast.darkSecondaryOnCanvas = await contrast(page, '.page-heading .muted', 'html')
      assert.ok(manifest.checks.contrast.darkSecondaryOnCanvas >= 4.5)
    }
    for (const [label, width, height] of sizes) {
      await page.setViewportSize({ width, height })
      await navigate(page, 'dashboard', 'Overview')
      await page.getByText('[DEMO] Home Item 13').waitFor()
      await shot(page, `overview-${label}-${mode}`, { width, height })
    }
  }
  const routes = [['products', 'Products'], ['warehouses', 'Warehouses'], ['vendors', 'Suppliers'], ['orders', 'Orders'], ['shipments', 'Shipments']]
  for (const mode of ['light', 'dark']) {
    await theme(page, mode)
    for (const [label, width, height] of [['desktop', 1440, 900], ['mobile', 390, 844]]) {
      await page.setViewportSize({ width, height })
      for (const [route, heading] of routes) {
        await navigate(page, route, heading)
        await page.getByRole('row').nth(1).waitFor()
        await shot(page, `${route}-${label}-${mode}`, { width, height })
      }
    }
  }
  await page.setViewportSize({ width: 1440, height: 900 }); await theme(page, 'light')
  await navigate(page, 'products', 'Products')
  await page.getByRole('searchbox', { name: 'Search products' }).fill('item 01')
  await page.getByRole('row').nth(1).waitFor()
  await shot(page, 'products-search-desktop-light', { width: 1440, height: 900 })
  await page.getByRole('searchbox', { name: 'Search products' }).fill('no-such-demo-product')
  await page.getByText('No matching records').waitFor()
  await shot(page, 'products-empty-search-desktop-light', { width: 1440, height: 900 })
  await page.getByRole('button', { name: 'Clear search and filter' }).click()
  await page.getByText('50 of 50 records').waitFor()
  await page.getByRole('combobox', { name: 'Filter products by category' }).selectOption('Office')
  await page.getByText('10 of 50 records').waitFor()
  await page.getByRole('combobox', { name: 'Sort products' }).selectOption('desc')
  await page.getByText('10 of 50 records').waitFor()
  await shot(page, 'products-filter-sort-desktop-light', { width: 1440, height: 900 })
  manifest.checks.searchFilterSort = true
  await navigate(page, 'products', 'Products')
  await page.getByRole('button', { name: 'View' }).first().click()
  await page.getByRole('heading', { name: /Product #/ }).waitFor()
  await shot(page, 'product-detail-desktop-light', { width: 1440, height: 900 }, true)
  assert.equal(await page.getByRole('button', { name: 'Edit' }).count(), 0)
  await page.getByRole('button', { name: 'Sign out' }).click()

  await login(page, writer)
  await navigate(page, 'products', 'Products')
  await page.getByRole('button', { name: 'New product' }).click()
  await shot(page, 'product-form-desktop-light', { width: 1440, height: 900 }, true)
  await page.getByLabel('Name', { exact: true }).fill('[DEMO] Duplicate SKU Check')
  await page.getByLabel('SKU').fill('DEMO-0001')
  await page.getByLabel('Unit price').fill('12')
  await page.getByRole('button', { name: 'Save', exact: true }).click()
  await page.getByRole('alert').filter({ hasText: 'Inventory constraint rejected' }).waitFor()
  await shot(page, 'product-validation-desktop-light', { width: 1440, height: 900 }, true)
  manifest.checks.duplicateSkuRejected = true
  await page.getByRole('button', { name: 'Cancel' }).click()
  await navigate(page, 'vendors', 'Suppliers')
  await page.getByRole('button', { name: 'View' }).first().click()
  await page.getByRole('heading', { name: /Supplier #/ }).waitFor()
  await shot(page, 'supplier-detail-desktop-light', { width: 1440, height: 900 }, true)
  await page.getByRole('button', { name: 'Delete supplier' }).click()
  await page.getByRole('alertdialog').waitFor()
  await shot(page, 'supplier-confirmation-desktop-light', { width: 1440, height: 900 })
  await page.keyboard.press('Escape')
  assert.equal(await page.getByRole('alertdialog').count(), 0)
  manifest.checks.dialogEscape = true
  for (const [route, heading, button] of [['orders', 'Orders', 'New order'], ['shipments', 'Shipments', 'New shipment']]) {
    await navigate(page, route, heading)
    await page.getByRole('button', { name: 'View' }).first().click()
    await page.getByRole('heading', { name: new RegExp(`${heading.slice(0, -1)} #`) }).waitFor()
    await shot(page, `${route}-detail-desktop-light`, { width: 1440, height: 900 }, true)
    await page.getByRole('button', { name: button }).click()
    await page.getByRole('heading', { name: button }).waitFor()
    await shot(page, `${route}-form-desktop-light`, { width: 1440, height: 900 }, true)
  }
  await page.setViewportSize({ width: 390, height: 844 })
  await navigate(page, 'products', 'Products')
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Overview' }).focus()
  await page.keyboard.press('Shift+Tab')
  assert.equal(await page.getByRole('button', { name: 'Sign out' }).evaluate(el => el === document.activeElement), true)
  await shot(page, 'mobile-navigation-light', { width: 390, height: 844 })
  await page.keyboard.press('Escape')
  assert.equal(await page.getByRole('button', { name: 'Open navigation' }).evaluate(el => el === document.activeElement), true)
  manifest.checks.mobileMenuFocusTrapAndReturn = true
  await theme(page, 'dark')
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await shot(page, 'mobile-navigation-dark', { width: 390, height: 844 })
  await page.keyboard.press('Escape')
  await page.getByRole('button', { name: 'New product' }).click()
  await shot(page, 'product-form-mobile-dark', { width: 390, height: 844 }, true)
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await page.getByRole('button', { name: 'Sign out' }).click()
  await shot(page, 'signin-mobile-dark', { width: 390, height: 844 })
  await page.setViewportSize({ width: 1440, height: 900 })
  await theme(page, 'light')
  await shot(page, 'signin-desktop-light', { width: 1440, height: 900 })
  await theme(page, 'dark')
  await shot(page, 'signin-desktop-dark', { width: 1440, height: 900 })
  await context.close()

  for (const state of ['loading', 'error']) {
    const isolated = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 })
    const view = await isolated.newPage(); track(view)
    await view.route('**/api/v1/analytics/dashboard', async route => {
      if (state === 'loading') { await new Promise(resolve => setTimeout(resolve, 2500)); await route.continue() }
      else await route.abort('failed')
    })
    await view.goto(base)
    await view.getByRole('textbox', { name: 'Access token' }).fill(reader)
    await view.getByRole('button', { name: 'Connect workspace' }).click()
    await view.getByText(state === 'loading' ? 'Loading inventory overview…' : 'Overview unavailable').waitFor()
    await shot(view, `overview-${state}-desktop-light`, { width: 1440, height: 900 })
    await isolated.close()
  }
  manifest.checks.loadingAndNetworkError = 'Induced delay and request failure; no data responses fabricated'
  assert.deepEqual(manifest.pageErrors, [])
  const unexpected = manifest.api.filter(item => item.status >= 400 && !(item.path === '/api/v1/products' && item.status === 409))
  assert.deepEqual(unexpected, [])
  writeFileSync(resolve(output, 'manifest.json'), JSON.stringify(manifest, null, 2) + '\n')
  console.log(JSON.stringify({ screenshots: manifest.screenshots.length, apiResponses: manifest.api.length, pageErrors: manifest.pageErrors.length, checks: manifest.checks }))
} finally {
  await browser.close()
}
