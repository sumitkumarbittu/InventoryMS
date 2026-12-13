import { execFileSync } from 'node:child_process'
import { randomUUID } from 'node:crypto'
import { fileURLToPath } from 'node:url'
import { chromium, expect } from '@playwright/test'

const root = fileURLToPath(new URL('../../', import.meta.url))
const url = process.env.IMS_COMPOSE_URL ?? 'http://127.0.0.1:8080'
const credentials = execFileSync('./launch.sh', ['credentials'], { cwd: root, encoding: 'utf8' })
const password = credentials.match(/^Password: (\S+)$/m)?.[1]
if (!password) throw new Error('The launcher did not provide a local password')

const browser = await chromium.launch()
try {
  const page = await browser.newPage({ baseURL: url })
  await page.goto('/')
  await expect(page.getByText('Database connected', { exact: true })).toBeVisible()
  await page.getByLabel('User ID').fill('inventory-admin')
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Overview', exact: true })).toBeVisible()

  await page.getByRole('link', { name: 'Suppliers', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Suppliers', exact: true })).toBeVisible()
  const supplier = process.env.IMS_COMPOSE_EXPECT_SUPPLIER ?? `Compose smoke ${randomUUID()}`
  if (!process.env.IMS_COMPOSE_EXPECT_SUPPLIER) {
    await page.getByRole('button', { name: 'New supplier' }).first().click()
    await page.getByLabel('Name', { exact: true }).fill(supplier)
    await page.getByRole('button', { name: 'Save', exact: true }).click()
    await expect(page.getByRole('cell', { name: supplier, exact: true })).toBeVisible()
  }
  await page.reload()
  await expect(page.getByRole('cell', { name: supplier, exact: true })).toBeVisible()
  console.log(supplier)
} finally {
  await browser.close()
}
