import { expect, test } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import { createHash } from 'node:crypto'
import { mkdirSync, writeFileSync } from 'node:fs'
import { dirname } from 'node:path'

const reader = process.env.IMS_E2E_READER_TOKEN
const writer = process.env.IMS_E2E_WRITER_TOKEN
const output = process.env.IMS_A11Y_RAW
if (!reader || !writer || !output) throw new Error('Individual identities and raw output path required')

const routes = [
  ['Overview', 'Overview'], ['Products', 'Products'], ['Warehouses', 'Warehouses'],
  ['Suppliers', 'Suppliers'], ['Orders', 'Orders'], ['Shipments', 'Shipments'],
  ['Stockout Alerts', 'Stockout Alerts'], ['Demand Forecasts', 'Demand Forecasts'],
  ['Reorder Recommendations', 'Reorder Recommendations'], ['Supplier & ABC Insights', 'Supplier & ABC Insights'],
] as const
const viewports = [
  ['desktop', 1440, 900], ['tablet', 768, 1024], ['mobile', 390, 844],
] as const

test('WCAG 2.2 AA, keyboard and accessibility-tree audit across populated workspaces', async ({ page }) => {
  test.setTimeout(300_000)
  const scans: { state: string, violations: { id: string, impact: string | null | undefined,
    targets: string[][], details: string[] }[], incomplete: { id: string, targets: string[][] }[] }[] = []
  const contrastChecks: { state: string, selector: string, ratio: number }[] = []
  async function scan(state: string) {
    const result = await new AxeBuilder({ page }).withTags([
      'wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa',
    ]).analyze()
    scans.push({ state, violations: result.violations.map(item => ({
      id: item.id, impact: item.impact, targets: item.nodes.map(node => node.target.map(String)),
      details: item.nodes.map(node => node.failureSummary ?? ''),
    })), incomplete: result.incomplete.map(item => ({ id: item.id,
      targets: item.nodes.map(node => node.target.map(String)) })) })
    const selectors = result.incomplete.filter(item => item.id === 'color-contrast')
      .flatMap(item => item.nodes.map(node => String(node.target[0])))
    if (selectors.length) {
      const ratios = await page.evaluate((targets) => {
        function luminance(value: string) {
          const channels = value.match(/[\d.]+/g)?.slice(0, 3).map(Number)
          if (!channels || channels.length !== 3) return NaN
          const linear = channels.map(channel => { const n = channel / 255
            return n <= 0.04045 ? n / 12.92 : ((n + 0.055) / 1.055) ** 2.4 })
          return linear[0] * 0.2126 + linear[1] * 0.7152 + linear[2] * 0.0722
        }
        return targets.map(selector => {
          const element = document.querySelector(selector)
          if (!element) return { selector, ratio: NaN }
          const foreground = getComputedStyle(element).color
          let background = ''
          for (let parent: Element | null = element; parent; parent = parent.parentElement) {
            const candidate = getComputedStyle(parent).backgroundColor
            if (candidate && !candidate.endsWith(', 0)') && candidate !== 'transparent') {
              background = candidate; break
            }
          }
          const [a, b] = [luminance(foreground), luminance(background)].sort((x, y) => y - x)
          return { selector, ratio: (a + .05) / (b + .05) }
        })
      }, selectors)
      for (const item of ratios) contrastChecks.push({ state, ...item })
      expect(ratios.every(item => Number.isFinite(item.ratio) && item.ratio >= 4.5),
        `${state}: manual contrast review of Axe inconclusive targets`).toBe(true)
    }
    if (process.env.IMS_A11Y_DIAGNOSTIC && result.violations.length) {
      console.log(JSON.stringify(scans.at(-1)))
      throw new Error(`Accessibility violation in ${state}`)
    }
  }
  await page.goto('/')
  await scan('sign-in-desktop-light')
  await page.getByRole('button', { name: 'Switch to dark theme' }).click()
  await scan('sign-in-desktop-dark')
  await page.getByRole('button', { name: 'Switch to light theme' }).click()
  await page.getByLabel('User ID').fill('browser-reader')
  await page.getByLabel('Password').fill(reader)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'Overview' })).toBeVisible()
  for (const [label, heading] of routes) {
    await page.setViewportSize({ width: 1440, height: 900 })
    await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: label }).click()
    await expect(page.getByRole('heading', { name: heading, exact: true })).toBeVisible()
    await page.waitForLoadState('networkidle')
    for (const [viewport, width, height] of viewports) {
      await page.setViewportSize({ width, height })
      const overflow = await page.evaluate(() => ({ width: innerWidth,
        scroll: document.documentElement.scrollWidth,
        elements: [...document.querySelectorAll('*')].filter(element =>
          element.getBoundingClientRect().right > innerWidth + 1 &&
          getComputedStyle(element).position !== 'absolute').slice(0, 8).map(element =>
            `${element.tagName}.${element.className}`),
      }))
      expect(overflow.scroll, `${label} ${viewport}: ${JSON.stringify(overflow)}`).toBeLessThanOrEqual(overflow.width)
      for (const theme of ['light', 'dark'] as const) {
        if (theme === 'dark') await page.getByRole('button', { name: 'Switch to dark theme' }).click()
        await scan(`${label}-${viewport}-${theme}`)
        if (theme === 'dark') await page.getByRole('button', { name: 'Switch to light theme' }).click()
      }
    }
  }
  await page.setViewportSize({ width: 390, height: 844 })
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await expect(page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Overview' })).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('button', { name: 'Open navigation' })).toBeFocused()
  await page.setViewportSize({ width: 1440, height: 900 })
  const tree = await page.locator('main').ariaSnapshot()
  expect(tree).toContain('Supplier & ABC Insights')
  expect(tree).toContain('Supplier reliability')
  await page.getByRole('button', { name: 'Sign out' }).click()
  await page.getByLabel('User ID').fill('browser-writer')
  await page.getByLabel('Password').fill(writer)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Products' }).click()
  await page.getByRole('button', { name: 'New product' }).click()
  await expect(page.getByRole('heading', { name: 'New product' })).toBeVisible()
  await scan('writer-product-form-desktop-light')
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Suppliers' }).click()
  await page.getByRole('button', { name: 'View' }).first().click()
  await page.getByRole('button', { name: 'Delete supplier' }).click()
  await expect(page.getByRole('alertdialog', { name: 'Delete supplier?' })).toBeVisible()
  await scan('writer-confirmation-dialog-desktop-light')
  const raw = JSON.stringify({ scans, contrast_checks: contrastChecks, accessibility_tree: tree }) + '\n'
  mkdirSync(dirname(output), { recursive: true })
  writeFileSync(output, raw)
  const failed = scans.filter(item => item.violations.length > 0)
  console.log(JSON.stringify({ scans: scans.length, failed_scans: failed.length,
    incomplete_checks: scans.reduce((total, item) => total + item.incomplete.length, 0),
    measured_contrast_nodes: contrastChecks.length,
    minimum_measured_contrast: Math.min(...contrastChecks.map(item => item.ratio)),
    raw_samples_sha256: createHash('sha256').update(raw).digest('hex'),
    violations: failed }))
  expect(failed).toEqual([])
})
