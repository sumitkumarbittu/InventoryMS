import { expect, test } from '@playwright/test'
import { createHash } from 'node:crypto'
import { mkdirSync, writeFileSync } from 'node:fs'
import { dirname } from 'node:path'
import { performance } from 'node:perf_hooks'

const token = process.env.IMS_E2E_READER_TOKEN
const output = process.env.IMS_PERF_RAW
if (!token || !output) throw new Error('Individual reader token and raw output path required')

function summary(samples: number[]) {
  const sorted = [...samples].sort((a, b) => a - b)
  return { n: sorted.length, p50_ms: sorted[Math.ceil(sorted.length * .5) - 1],
    p95_ms: sorted[Math.ceil(sorted.length * .95) - 1], max_ms: sorted.at(-1) }
}

test('cold dashboard, warm navigation and server-backed search meet prototype targets', async ({ browser }) => {
  test.setTimeout(240_000)
  const cold: number[] = []
  let page: Awaited<ReturnType<typeof browser.newPage>> | null = null
  let context: Awaited<ReturnType<typeof browser.newContext>> | null = null
  for (let index = 0; index < 30; index++) {
    context = await browser.newContext({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' })
    page = await context.newPage()
    const start = performance.now()
    await page.goto('/', { waitUntil: 'load' })
    await page.getByLabel('User ID').fill('browser-reader')
    await page.getByLabel('Password').fill(token)
    await page.getByRole('button', { name: 'Sign in' }).click()
    await expect(page.getByRole('heading', { name: 'Overview' })).toBeVisible()
    await expect(page.getByText('Inventory at cost')).toBeVisible()
    cold.push(performance.now() - start)
    if (index < 29) { await context.close(); page = null; context = null }
  }
  if (!page || !context) throw new Error('No warm browser context')
  const navigation: number[] = []
  const nav = page.getByRole('navigation', { name: 'Main navigation' })
  for (let index = 0; index < 50; index++) {
    let start = performance.now()
    await nav.getByRole('link', { name: 'Products' }).click()
    await expect(page.getByRole('heading', { name: 'Products', exact: true })).toBeVisible()
    await expect(page.getByRole('row', { name: /DEMO-0001/ })).toBeVisible()
    navigation.push(performance.now() - start)
    start = performance.now()
    await nav.getByRole('link', { name: 'Overview' }).click()
    await expect(page.getByRole('heading', { name: 'Overview' })).toBeVisible()
    await expect(page.getByText('Inventory at cost')).toBeVisible()
    navigation.push(performance.now() - start)
  }
  await nav.getByRole('link', { name: 'Products' }).click()
  const search = page.getByRole('searchbox', { name: 'Search products' })
  const filtering: number[] = []
  for (let index = 0; index < 100; index++) {
    const sku = `DEMO-${String(index % 50 + 1).padStart(4, '0')}`
    const start = performance.now()
    await search.fill(sku)
    await expect(page.getByRole('row', { name: new RegExp(sku) })).toBeVisible()
    filtering.push(performance.now() - start)
  }
  await context.close()
  const raw = JSON.stringify({ cold_dashboard_ms: cold, navigation_ms: navigation, search_ms: filtering }) + '\n'
  mkdirSync(dirname(output), { recursive: true })
  writeFileSync(output, raw)
  const result = { environment: 'local_disposable_production_build', viewport: '1440x900',
    raw_samples_sha256: createHash('sha256').update(raw).digest('hex'),
    dashboard_cold: summary(cold), navigation_warm: summary(navigation), search_warm: summary(filtering) }
  console.log(JSON.stringify(result))
  expect(result.dashboard_cold.p95_ms).toBeLessThanOrEqual(3000)
  expect(result.navigation_warm.p95_ms).toBeLessThanOrEqual(500)
  expect(result.search_warm.p95_ms).toBeLessThanOrEqual(500)
})
