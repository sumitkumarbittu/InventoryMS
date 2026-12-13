import { expect, test } from '@playwright/test'
import { mkdirSync } from 'node:fs'

const readerToken = process.env.IMS_E2E_READER_TOKEN
if (!readerToken) throw new Error('Individual reader test token required')

test('reader inspects separate processed datasets and exports observed summary', async ({ page, request }) => {
  test.setTimeout(60_000)
  await page.goto('/')
  await page.getByLabel('User ID').fill('browser-reader')
  await page.getByLabel('Password').fill(readerToken)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.goto('/datasets')
  await expect(page.getByRole('heading', { name: 'Datasets', exact: true })).toBeVisible()
  await expect(page.getByText('Research files stay local.')).toBeVisible()
  await expect(page.getByRole('button', { name: /Walmart M5/ })).toContainText('Validated and processed')
  await expect(page.getByRole('region', { name: 'Walmart M5 inspection' })).toContainText('46,584')
  await expect(page.getByRole('img', { name: /observed item sales/ })).toBeVisible()
  await page.getByRole('button', { name: /DataCo Supply Chain/ }).focus()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('region', { name: 'DataCo Supply Chain inspection' })).toBeVisible()
  await page.getByRole('button', { name: /FreshRetailNet-50K/ }).focus()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('region', { name: 'FreshRetailNet-50K inspection' })).toContainText('2,328')
  await expect(page.getByRole('img', { name: /normalized observed sales/ })).toBeVisible()
  if (process.env.IMS_VISUAL_DIR) {
    mkdirSync(process.env.IMS_VISUAL_DIR, { recursive: true })
    await page.screenshot({ path: `${process.env.IMS_VISUAL_DIR}/datasets-desktop.png`, fullPage: true })
  }
  await page.setViewportSize({ width: 390, height: 844 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await page.getByRole('button', { name: 'Switch to dark theme' }).click()
  await expect.poll(() => page.evaluate(() => document.documentElement.dataset.theme)).toBe('dark')
  await page.getByRole('button', { name: 'Switch to light theme' }).click()
  if (process.env.IMS_VISUAL_DIR) {
    await page.screenshot({ path: `${process.env.IMS_VISUAL_DIR}/datasets-mobile.png`, fullPage: true })
  }
  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Export summary CSV' }).click()
  expect((await download).suggestedFilename()).toBe('freshretail-summary.csv')
  const unauthorized = await request.get('http://127.0.0.1:8105/api/v1/datasets')
  expect(unauthorized.status()).toBe(401)
})
