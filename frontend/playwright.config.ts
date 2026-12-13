import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  retries: 0,
  reporter: process.env.IMS_JUNIT_PATH
    ? [['list'], ['junit', { outputFile: process.env.IMS_JUNIT_PATH }]]
    : [['list']],
  use: { baseURL: 'http://127.0.0.1:4173', browserName: 'chromium', trace: 'retain-on-failure' },
  webServer: {
    command: process.env.IMS_PERF_BUILD
      ? 'npm run preview -- --host 127.0.0.1 --port 4173 --strictPort --bypass-lock'
      : 'npm run dev -- --host 127.0.0.1 --port 4173 --strictPort --bypass-lock',
    url: 'http://127.0.0.1:4173',
    reuseExistingServer: !process.env.CI && !process.env.IMS_E2E_REAL,
    timeout: 30_000,
  },
})
