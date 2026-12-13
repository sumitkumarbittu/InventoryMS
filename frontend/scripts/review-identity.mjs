// Capture the current shell with real API responses from the isolated demo database.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { chromium } from '@playwright/test'

const root = resolve(import.meta.dirname, '../..')
const output = resolve(root, 'engineering/evidence/phase-04/identity-review')
const base = 'http://127.0.0.1:4174'
const token = process.env.IMS_REVIEW_READER_TOKEN
if (!token) throw new Error('Isolated reader token required')
mkdirSync(output, { recursive: true })
const results = []
const browser = await chromium.launch({ headless: true })
try {
  for (const theme of ['light', 'dark']) {
    for (const [name, width, height] of [
      ['desktop', 1440, 900], ['laptop', 1280, 800],
      ['tablet', 768, 1024], ['mobile', 390, 844],
    ]) {
      const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1 })
      const page = await context.newPage()
      const errors = []
      page.on('pageerror', error => errors.push(error.message))
      await page.goto(base)
      await page.getByRole('textbox', { name: 'Access token' }).fill(token)
      await page.getByRole('button', { name: 'Connect workspace' }).click()
      await page.getByRole('heading', { name: 'Overview' }).waitFor()
      await page.getByText('Synthetic demonstration data').waitFor()
      await page.getByText('browser-review-reader').waitFor({ state: 'attached' })
      await page.getByText('[DEMO] Home Item 13').waitFor()
      if (theme === 'dark') await page.getByRole('button', { name: 'Switch to dark theme' }).click()
      assert.equal(await page.locator('html').getAttribute('data-theme'), theme)
      assert.equal(await page.getByRole('button', { name: 'New product' }).count(), 0)
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false)
      const file = resolve(output, `overview-${name}-${theme}.png`)
      await page.screenshot({ path: file, animations: 'disabled' })
      const bytes = readFileSync(file)
      assert.equal(bytes.readUInt32BE(16), width)
      assert.equal(bytes.readUInt32BE(20), height)
      assert.deepEqual(errors, [])
      results.push({ name: `overview-${name}-${theme}`, width, height,
        sha256: createHash('sha256').update(bytes).digest('hex') })
      await context.close()
    }
  }
  writeFileSync(resolve(output, 'manifest.json'), JSON.stringify({
    source: 'real local FastAPI and React with isolated synthetic PostgreSQL records',
    capturedAt: new Date().toISOString(), screenshots: results,
  }, null, 2) + '\n')
  console.log(`Captured ${results.length} current shell screenshots with individual reader identity`)
} finally {
  await browser.close()
}
