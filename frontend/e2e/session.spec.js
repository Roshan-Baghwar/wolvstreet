import { expect, test } from '@playwright/test'
import identity from './identity.json' with { type: 'json' }

// Issue #98 slice A: the session foundation in a real browser against the
// real API. Interception is used only to stand in for an outage or a refused
// request; every success is the backend's own answer.

const ME = '**/api/v1/auth/me'
const LOGOUT = '**/api/v1/auth/logout'

// Counts completed /auth/me reads, so a redirect loop shows up as a number.
// The dev server runs React's StrictMode, which mounts effects twice and so
// starts and aborts one extra read; an aborted read never finishes.
function countMe(page) {
  const counter = { reads: 0 }
  page.on('requestfinished', request => { if (new URL(request.url()).pathname === '/api/v1/auth/me') counter.reads += 1 })
  return counter
}

// Each journey signs in as its own seeded identity (e2e/identity.json).
const account = n => identity.email.replace('{n}', String(n))

async function signIn(page, { email, password = identity.password }) {
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
}

test('a direct load of a protected route while anonymous goes to sign-in once, without a loop', async ({ page }) => {
  const me = countMe(page)
  await page.goto('/account')
  await expect(page).toHaveURL('/auth/sign-in')
  await expect(page.getByRole('heading', { level: 1, name: 'Sign in' })).toBeVisible()
  await page.waitForTimeout(500)
  expect(me.reads).toBe(1)
  await page.reload()
  await expect(page.getByRole('heading', { level: 1, name: 'Sign in' })).toBeVisible()
})

test('sign-in sets the session cookie, /auth/me confirms it, and refresh restores the session', async ({ page, context }) => {
  await page.goto('/auth/sign-in')
  await signIn(page, { email: account(2) })
  await expect(page).toHaveURL('/account')
  await expect(page.getByRole('heading', { level: 1, name: 'Your WOLVSTREET' })).toBeVisible()
  await expect(page.getByText(account(2))).toBeVisible()
  await expect(page.getByText(`Signed in as ${identity.full_name}`)).toBeAttached()

  const cookies = await context.cookies()
  const session = cookies.find(cookie => cookie.name === '__Host-wolvstreet_session')
  expect(session).toMatchObject({ httpOnly: true, secure: true, sameSite: 'Strict', path: '/' })
  expect(await page.evaluate(() => [document.cookie, localStorage.length, sessionStorage.length])).toEqual(['', 0, 0])

  await page.reload()
  await expect(page.getByRole('heading', { level: 1, name: 'Your WOLVSTREET' })).toBeVisible()
  await page.goto('/auth/sign-in')
  await expect(page).toHaveURL('/account', { timeout: 5_000 })
})

test('a refused sign-in keeps the email, clears the password and moves focus to the message', async ({ page }) => {
  await page.goto('/auth/sign-in')
  await signIn(page, { email: account(3), password: 'not-the-password-at-all' })
  const message = page.getByText('Incorrect email or password.')
  await expect(message).toBeVisible()
  await expect(page.locator('.ws-form-error')).toBeFocused()
  await expect(page.getByLabel('Email')).toHaveValue(account(3))
  await expect(page.getByLabel('Password')).toHaveValue('')
  await expect(page).toHaveURL('/auth/sign-in')
})

test('sign-in works with the keyboard alone', async ({ page }) => {
  await page.goto('/auth/sign-in')
  await expect(page.getByLabel('Email')).toBeVisible()
  await page.keyboard.press('Tab') // skip link
  await page.keyboard.press('Tab') // mark
  await page.keyboard.press('Tab') // Back to WOLVSTREET
  await page.keyboard.press('Tab') // the Access switch: Sign in
  await page.keyboard.press('Tab') // the Access switch: Create WOLVSTREET ID
  await page.keyboard.press('Tab')
  await expect(page.getByLabel('Email')).toBeFocused()
  await page.keyboard.type(account(4))
  await page.keyboard.press('Tab')
  await expect(page.getByLabel('Password')).toBeFocused()
  await page.keyboard.type(identity.password)
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL('/account')
})

test('an outage is unavailable, not signed out: no redirect, and a retry recovers', async ({ page }) => {
  await page.route(ME, route => route.fulfill({ status: 503, contentType: 'application/json', body: '{"detail":{"code":"internal_error","message":"x"}}' }))
  await page.goto('/account')
  await expect(page.getByRole('heading', { level: 1, name: 'Not available' })).toBeVisible()
  await expect(page).toHaveURL('/account')

  await page.unroute(ME)
  await page.route(ME, route => route.abort('internetdisconnected'))
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Not available' })).toBeVisible()
  await expect(page).toHaveURL('/account')

  await page.unroute(ME)
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page).toHaveURL('/auth/sign-in') // the real answer: anonymous
})

test('sign-out is claimed only on its 204; a refusal keeps the session; an ambiguous failure is reconciled', async ({ page }) => {
  await page.goto('/auth/sign-in')
  await signIn(page, { email: account(6) })
  await expect(page).toHaveURL('/account')

  await page.route(LOGOUT, route => route.fulfill({ status: 403, contentType: 'application/json', body: '{"detail":{"code":"request_origin_rejected","message":"x"}}' }))
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page.getByRole('status')).toHaveText('Sign-out did not complete. You are still signed in.')
  await expect(page.getByRole('heading', { level: 1, name: 'Your WOLVSTREET' })).toBeVisible()

  await page.unroute(LOGOUT)
  await page.route(LOGOUT, route => route.abort('connectionreset'))
  await page.getByRole('button', { name: 'Sign out' }).click()
  // /auth/me still answers 200 (the request never reached the server).
  await expect(page.getByRole('status')).toHaveText('Sign-out did not complete. You are still signed in.')
  await expect(page.getByRole('heading', { level: 1, name: 'Your WOLVSTREET' })).toBeVisible()

  await page.unroute(LOGOUT)
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page).toHaveURL('/auth/sign-in')
  await expect(page.getByRole('status')).toHaveText('You have signed out.')
  await page.goto('/account')
  await expect(page).toHaveURL('/auth/sign-in')
})

test('an ambiguous sign-out that did end the session settles as signed out', async ({ page }) => {
  await page.goto('/auth/sign-in')
  await signIn(page, { email: account(7) })
  await expect(page).toHaveURL('/account')
  // The server signs out, but the reply is lost.
  await page.route(LOGOUT, async route => {
    await route.fetch()
    await route.abort('connectionreset')
  })
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page).toHaveURL('/auth/sign-in')
  await expect(page.getByRole('status')).toHaveText('You have signed out.')
})

test('focus revalidation picks up a sign-in from another tab, at most once per interval', async ({ context }) => {
  const first = await context.newPage()
  await first.clock.install()
  const me = countMe(first)
  await first.goto('/auth/sign-in')
  await expect(first.getByRole('heading', { level: 1, name: 'Sign in' })).toBeVisible()

  const second = await context.newPage()
  await second.goto('/auth/sign-in')
  await signIn(second, { email: account(8) })
  await expect(second).toHaveURL('/account')

  await first.evaluate(() => window.dispatchEvent(new Event('focus')))
  await first.waitForTimeout(300)
  expect(me.reads).toBe(1) // inside the interval: no read

  await first.clock.fastForward(16_000)
  await first.evaluate(() => window.dispatchEvent(new Event('focus')))
  await expect(first).toHaveURL('/account')
  expect(me.reads).toBe(2)
})

test('a throttled sign-in shows the Retry-After wait and does not retry by itself', async ({ page }) => {
  const email = account(12)
  await page.goto('/auth/sign-in')
  for (let attempt = 1; attempt <= 10; attempt += 1) {
    await signIn(page, { email, password: `wrong-password-${attempt}` })
    await expect(page.getByText('Incorrect email or password.')).toBeVisible()
  }
  let logins = 0
  page.on('request', request => { if (new URL(request.url()).pathname === '/api/v1/auth/login') logins += 1 })
  await signIn(page, { email })
  await expect(page.getByText('Too many sign-in attempts. Try again when the timer ends.')).toBeVisible()
  await expect(page.locator('.ws-form-error')).toBeFocused()
  await expect(page.getByText(/^Try again in \d+ s$/)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Sign in' })).toBeDisabled()
  await page.waitForTimeout(2_000)
  expect(logins).toBe(1)
  await expect(page).toHaveURL('/auth/sign-in')
})
