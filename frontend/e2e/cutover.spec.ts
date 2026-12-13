import { expect, test } from '@playwright/test'

test('React reaches live FastAPI through the development proxy', async ({ page }) => {
  const userId = process.env.IMS_E2E_USER_ID
  const password = process.env.IMS_E2E_PASSWORD
  if (!userId || !password) throw new Error('IMS_E2E_USER_ID and IMS_E2E_PASSWORD are required')
  const apiResponses: Array<{ path: string, status: number }> = []
  page.on('response', response => {
    const path = new URL(response.url()).pathname
    if (path === '/api/v1/login' || path === '/api/v1/products') {
      apiResponses.push({ path, status: response.status() })
    }
  })
  await page.goto('/')
  await expect(page.getByRole('status')).toContainText('Database connected')
  await page.getByLabel('User ID').fill(userId)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'Overview' })).toBeVisible()
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Products', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Products', exact: true })).toBeVisible()
  await expect.poll(() => apiResponses.length).toBeGreaterThanOrEqual(2)
  expect(apiResponses.some(result => result.path === '/api/v1/login')).toBe(true)
  expect(apiResponses.some(result => result.path === '/api/v1/products')).toBe(true)
  expect(apiResponses.every(result => result.status === 200)).toBe(true)
  expect(await page.evaluate(() => JSON.stringify(localStorage))).not.toContain(password)
})
