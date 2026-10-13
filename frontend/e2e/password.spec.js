import { expect, test } from '@playwright/test'
import identity from './identity.json' with { type: 'json' }

// Issue #134 (G-1): the self-service password change against the real API
// (D-29). Each journey uses its own seeded identity (19-22, 25, unused by
// any other spec), so changing a password never affects another journey.
// Interception stands in only for answers the backend cannot be made to give
// deterministically (a throttle without its ten attempts, an outage, a lost
// answer, a session that ends mid-change); every success is the backend's.

const CHANGE = '**/api/v1/auth/change-password'
const ME = '**/api/v1/auth/me'
const UNAUTHENTICATED = { detail: { code: 'authentication_required', message: 'Authentication required.' } }
const NEW_PASSWORD = 'e2e-only-copper-meadow-teapot'

const account = n => identity.email.replace('{n}', String(n))

async function signIn(page, { email, password = identity.password }) {
  await page.goto('/auth/sign-in')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
}

async function openChangePassword(page, n) {
  await signIn(page, { email: account(n) })
  await expect(page).toHaveURL('/account')
  await page.getByRole('link', { name: 'Change password' }).click()
  await expect(page).toHaveURL('/account/password')
  await expect(page.getByRole('heading', { level: 1, name: 'Change password' })).toBeVisible()
}

async function change(page, { current = identity.password, next = NEW_PASSWORD } = {}) {
  await page.getByLabel('Current password').fill(current)
  await page.getByLabel('New password').fill(next)
  await page.getByRole('button', { name: 'Change password' }).click()
}

// Whether a fresh browser can sign in with this password: a new context, so
// no cookie of the journey's own browsers is involved.
async function canSignIn(browser, email, password) {
  const context = await browser.newContext()
  const page = await context.newPage()
  await signIn(page, { email, password })
  const outcome = await Promise.race([
    page.waitForURL('/account').then(() => true),
    page.getByText('Incorrect email or password.').waitFor().then(() => false),
  ])
  await context.close()
  return outcome
}

test('a change keeps this browser signed in, signs the other one out, and only the new password works', async ({ page, browser }) => {
  const email = account(19)
  const other = await browser.newContext()
  const second = await other.newPage()
  await signIn(second, { email })
  await expect(second).toHaveURL('/account')

  await openChangePassword(page, 19)
  await change(page)
  const heading = page.getByRole('heading', { level: 1, name: 'Password changed' })
  await expect(heading).toBeFocused()
  await expect(page.getByRole('status')).toContainText('Your password has been changed. You are still signed in here.')
  await expect(page).toHaveURL('/account/password')
  await expect(page.getByLabel('Current password')).toHaveCount(0) // the fields went with the form
  expect(await page.evaluate(() => [location.search, location.hash, localStorage.length, sessionStorage.length])).toEqual(['', '', 0, 0])

  expect((await page.request.get('/api/v1/auth/me')).status()).toBe(200) // the new cookie (D-29)
  await page.getByRole('link', { name: 'Back to Your WOLVSTREET' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Your WOLVSTREET' })).toBeVisible()

  // The other browser keeps its rendered page until it asks: then it is signed out.
  expect((await second.request.get('/api/v1/auth/me')).status()).toBe(401)
  await second.reload()
  await expect(second).toHaveURL('/auth/sign-in')
  await other.close()

  expect(await canSignIn(browser, email, identity.password)).toBe(false)
  expect(await canSignIn(browser, email, NEW_PASSWORD)).toBe(true)
})

test('a wrong current password clears only that field, moves focus to the message and changes nothing', async ({ page, browser }) => {
  await openChangePassword(page, 20)
  await change(page, { current: 'not-the-current-password' })
  const message = page.locator('.ws-form-error')
  await expect(message).toContainText('The current password is incorrect. Your password has not been changed.')
  await expect(message).toBeFocused()
  await expect(page.getByLabel('Current password')).toHaveValue('')
  await expect(page.getByLabel('Current password')).toHaveAttribute('aria-invalid', 'true')
  await expect(page.getByLabel('New password')).toHaveValue(NEW_PASSWORD)
  await expect(page.getByRole('heading', { level: 1, name: 'Change password' })).toBeVisible()
  expect((await page.request.get('/api/v1/auth/me')).status()).toBe(200)
  expect(await canSignIn(browser, account(20), identity.password)).toBe(true)
})

test('a new password the policy refuses shows the server\'s reason on that field and changes nothing', async ({ page, browser }) => {
  await openChangePassword(page, 21)
  for (const [next, reason] of [
    ['short-one', 'Password must be at least 12 characters.'],
    ['Wolvstreet-2026!', 'Password must not be based on WOLVSTREET, your email address or your name.'],
  ]) {
    await change(page, { next })
    await expect(page.locator('.ws-form-error')).toContainText('Check the highlighted fields.')
    await expect(page.getByLabel('New password')).toHaveAttribute('aria-invalid', 'true')
    await expect(page.locator('.ws-field-error')).toHaveText(reason)
    await expect(page.getByLabel('Current password')).toHaveValue(identity.password)
  }
  expect(await canSignIn(browser, account(21), identity.password)).toBe(true)
})

test('a throttled change waits for Retry-After with the form disabled, and never retries by itself', async ({ page }) => {
  await openChangePassword(page, 22)
  let changes = 0
  page.on('request', request => { if (new URL(request.url()).pathname === '/api/v1/auth/change-password') changes += 1 })
  await page.route(CHANGE, route => route.fulfill({
    status: 429, headers: { 'Retry-After': '30' },
    json: { detail: { code: 'password_change_throttled', message: 'Too many password change attempts. Try again later.' } },
  }))
  await change(page)
  await expect(page.locator('.ws-form-error')).toContainText('Too many password change attempts. Your password has not been changed. Try again when the timer ends.')
  await expect(page.locator('.ws-form-error')).toBeFocused()
  await expect(page.getByText(/^Try again in \d+ s$/)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Change password' })).toBeDisabled()
  await page.waitForTimeout(2_000)
  expect(changes).toBe(1)
})

test('a throttle with no usable Retry-After never leaves the form disabled', async ({ page }) => {
  await openChangePassword(page, 22)
  await page.route(CHANGE, route => route.fulfill({
    status: 429, headers: { 'Retry-After': 'soon' },
    json: { detail: { code: 'password_change_throttled', message: 'Too many password change attempts. Try again later.' } },
  }))
  await change(page)
  await expect(page.locator('.ws-form-error')).toContainText('Wait a few minutes, then try again.')
  await expect(page.getByText(/^Try again in \d+ s$/)).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Change password' })).toBeEnabled()
})

test('a lost answer (5xx or no response) is unconfirmed, claims nothing, keeps the form and is not retried', async ({ page }) => {
  await openChangePassword(page, 22)
  let changes = 0
  page.on('request', request => { if (new URL(request.url()).pathname === '/api/v1/auth/change-password') changes += 1 })
  for (const answer of [route => route.fulfill({ status: 502, body: 'Bad gateway' }), route => route.abort('connectionreset')]) {
    await page.unroute(CHANGE)
    await page.route(CHANGE, answer)
    await change(page)
    const message = page.locator('.ws-form-error')
    await expect(message).toContainText('WOLVSTREET could not confirm whether your password was changed.')
    await expect(message).toContainText('try your new password first')
    await expect(message).not.toContainText(/has not been changed|has been changed|nothing has changed/i)
    await expect(message).toBeFocused()
    await expect(page.getByRole('heading', { level: 1, name: 'Change password' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Change password' })).toBeEnabled()
  }
  await page.waitForTimeout(1_000)
  expect(changes).toBe(2)
  await expect(page).toHaveURL('/account/password')
})

test('a 401 asks the session again and goes to sign-in, never claiming a change', async ({ page }) => {
  await openChangePassword(page, 22)
  await page.route(CHANGE, route => route.fulfill({ status: 401, json: UNAUTHENTICATED }))
  await page.route(ME, route => route.fulfill({ status: 401, json: UNAUTHENTICATED }))
  await change(page)
  await expect(page).toHaveURL('/auth/sign-in')
  await expect(page.getByRole('heading', { level: 1, name: 'Sign in' })).toBeVisible()
  await expect(page.getByText(/Password changed|has been changed/)).toHaveCount(0)
})

test('an anonymous /account/password goes to sign-in once, without a loop', async ({ page }) => {
  let reads = 0
  page.on('requestfinished', request => { if (new URL(request.url()).pathname === '/api/v1/auth/me') reads += 1 })
  await page.goto('/account/password')
  await expect(page).toHaveURL('/auth/sign-in')
  await expect(page.getByRole('heading', { level: 1, name: 'Sign in' })).toBeVisible()
  await page.waitForTimeout(500)
  expect(reads).toBe(1)
})

test('the page works with the keyboard alone and fits a 320px screen', async ({ page, browser }) => {
  await page.setViewportSize({ width: 320, height: 800 })
  await signIn(page, { email: account(25) })
  await expect(page).toHaveURL('/account')
  await page.goto('/account/password')
  await expect(page.getByRole('heading', { level: 1, name: 'Change password' })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)

  await page.getByLabel('Current password').focus()
  await page.keyboard.type(identity.password)
  await page.keyboard.press('Tab')
  await expect(page.getByLabel('New password')).toBeFocused()
  await page.keyboard.type(NEW_PASSWORD)
  await page.keyboard.press('Tab')
  await expect(page.getByRole('button', { name: 'Change password' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { level: 1, name: 'Password changed' })).toBeFocused()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: 'Back to Your WOLVSTREET' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL('/account')
  expect(await canSignIn(browser, account(25), NEW_PASSWORD)).toBe(true)
})
