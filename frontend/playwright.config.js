import { defineConfig, devices } from '@playwright/test'

// The browser suite (Issue #98): the security-critical journeys the node:test
// suite cannot see (redirects, cookies, focus, history), against the real API
// started by e2e/backend.py. Chromium only: it accepts the Secure __Host-
// session cookie on http://localhost, as production browsers do on HTTPS;
// cross-browser and cross-host behaviour is a deployment check.
// WOLVS_E2E_PYTHON is the backend's Python (default: backend/.venv).
const python = process.env.WOLVS_E2E_PYTHON
  ?? (process.platform === 'win32' ? '../backend/.venv/Scripts/python.exe' : '../backend/.venv/bin/python')
// WOLVS_E2E_PROXY_DEBUG=1 turns on Vite's proxy debug log (DEBUG=vite:proxy),
// one line per proxied /api request, for a diagnostic run only. It is off by
// default, so normal runs stay quiet (Issue #98 /auth/me stall investigation).
const proxyDebug = process.env.WOLVS_E2E_PROXY_DEBUG === '1' ? { DEBUG: 'vite:proxy' } : undefined

export default defineConfig({
  testDir: 'e2e',
  fullyParallel: false, // one seeded identity, one backend
  workers: 1,
  retries: 0, // a flaky journey is a finding, not something to mask
  forbidOnly: Boolean(process.env.CI),
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: 'http://localhost:5174',
    trace: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    { command: `"${python}" e2e/backend.py`, url: 'http://127.0.0.1:8000/api/v1/health', reuseExistingServer: false, timeout: 60_000 },
    { command: 'npm run dev', url: 'http://localhost:5174/', reuseExistingServer: !process.env.CI, timeout: 60_000, env: proxyDebug },
  ],
})
