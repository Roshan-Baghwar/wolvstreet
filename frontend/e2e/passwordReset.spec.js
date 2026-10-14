import { expect, test } from '@playwright/test'
import identity from './identity.json' with { type: 'json' }

// Issue #138 (G-2B): the password reset (D-10) against the real API and the
// real reset link, read from the e2e mailbox (e2e/backend.py). Journeys that
// need a real link each use their own seeded identity (26-28, unused by any
// other spec): the backend's per-identity cooldown would merge a second
// request, and a reset changes the password. Interception stands in only for
// answers the backend cannot be made to give deterministically (a throttle
// without its twenty attempts, an outage, a lost answer, an origin refusal),
// with a well-formed token no identity holds. Both endpoints are counted per
// client IP, and the whole suite is one IP: this spec makes few real calls.

const MAILBOX = 'http://127.0.0.1:8025/'
const REQUEST = '**/api/v1/auth/password-reset/request'
const COMPLETE = '**/api/v1/auth/password-reset/complete'
const NEW_PASSWORD = 'e2e-only-silver-orchard-kettle'
const UNUSED_TOKEN = 'e2e-unused-reset-token-value-0000000000000'
const ACCEPTED = 'Request received. The answer is the same for every address, so this page cannot confirm whether a reset link was issued or delivered.'
const UNUSABLE = 'This password reset link cannot be used.'

const account = n => identity.email.replace('{n}', String(n))

async function signIn(page, { email, password = identity.password }) {
  await page.goto('/auth/sign-in')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
}

// Whether a fresh browser can sign in with this password.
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

async function requestReset(page, email) {
  await page.goto('/auth/forgot')
  await page.getByLabel('Email').fill(email)
  await page.getByRole('button', { name: 'Request reset link' }).click()
  await expect(page.getByRole('status')).toHaveText(new RegExp(`^${ACCEPTED.replace(/[.]/g, '\\.')}`))
}

const resetMessages = async (request, address) => (await (await request.get(MAILBOX)).json())
  .filter(message => message.to === address && /\/auth\/reset#token=/.test(message.body))

// The reset link the worker sent to `address`, as a path.
async function resetLink(request, address) {
  let link = null
  await expect.poll(async () => {
    const body = (await resetMessages(request, address)).at(-1)?.body ?? ''
    link = body.match(/http:\/\/localhost:5174(\/auth\/reset#token=[A-Za-z0-9_-]+)/)?.[1] ?? null
    return link
  }, { timeout: 15_000 }).not.toBeNull()
  return link
}

async function setPassword(page, password) {
  await page.getByLabel('New password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Set new password' }).click()
}

// Every request URL and console line of the page, to show that neither the
// token nor the password leaves the request body.
function watch(page) {
  const seen = { urls: [], console: [], completions: 0 }
  page.on('request', request => {
    seen.urls.push(request.url())
    if (new URL(request.url()).pathname === '/api/v1/auth/password-reset/complete') seen.completions += 1
  })
  page.on('console', message => seen.console.push(message.text()))
  return seen
}

test('sign-in leads to the request page, whose answer is the same for every address', async ({ page, request }) => {
  await page.goto('/auth/sign-in')
  await page.getByRole('link', { name: 'Forgot your password?' }).click()
  await expect(page).toHaveURL('/auth/forgot')
  await expect(page.getByRole('heading', { level: 1, name: 'Reset your password' })).toBeVisible()
  await expect(page).toHaveTitle('Reset your password — WOLVSTREET')

  const unknown = `e2e.nobody.${Date.now()}@example.com`
  await requestReset(page, unknown)
  const answerUnknown = await page.getByRole('status').innerText()
  await requestReset(page, account(28))
  expect(await page.getByRole('status').innerText()).toBe(answerUnknown)
  await expect(page.getByText(/most recent|latest/i)).toHaveCount(0)
  // Only the seeded identity has a link; the page could not tell them apart.
  await resetLink(request, account(28))
  expect(await resetMessages(request, unknown)).toHaveLength(0)
  expect(await page.evaluate(() => [location.search, location.hash, localStorage.length, sessionStorage.length])).toEqual(['', '', 0, 0])
})

test('a real link: the fragment leaves at once, a policy refusal keeps it, a reset signs everyone out and signs nobody in', async ({ page, browser, request }) => {
  const email = account(26)
  const other = await browser.newContext()
  const second = await other.newPage()
  await signIn(second, { email })
  await expect(second).toHaveURL('/account')

  await requestReset(page, email)
  const link = await resetLink(request, email)
  const token = link.split('#token=')[1]
  const seen = watch(page)
  await page.goto(link)
  await expect(page.getByRole('heading', { level: 1, name: 'Choose a new password' })).toBeVisible()
  await expect(page).toHaveURL('/auth/reset') // the token has left the address bar
  expect(await page.evaluate(() => [location.search, location.hash])).toEqual(['', ''])
  await expect(page).toHaveTitle('Choose a new password — WOLVSTREET')

  // The policy refuses: its reason on the field, and the link still works.
  await setPassword(page, 'short-one')
  await expect(page.locator('.ws-form-error')).toContainText('Check the highlighted fields.')
  await expect(page.locator('.ws-form-error')).toBeFocused()
  await expect(page.getByLabel('New password', { exact: true })).toHaveAttribute('aria-invalid', 'true')
  await expect(page.locator('.ws-field-error')).toHaveText('Password must be at least 12 characters.')

  await setPassword(page, NEW_PASSWORD)
  const heading = page.getByRole('heading', { level: 1, name: 'Password reset' })
  await expect(heading).toBeFocused()
  await expect(page.getByRole('status')).toHaveText('Your password has been reset. Every browser and device where you were signed in has been signed out, including this one. Sign in with your new password.')
  await expect(page).toHaveURL('/auth/reset') // no sign-in, no destination
  await expect(page.getByLabel('New password', { exact: true })).toHaveCount(0)
  expect((await page.request.get('/api/v1/auth/me')).status()).toBe(401)
  expect((await second.request.get('/api/v1/auth/me')).status()).toBe(401)
  await other.close()

  // Neither the token nor the password went anywhere but the request body.
  expect(seen.completions).toBe(2)
  for (const url of seen.urls) {
    expect(url).not.toContain(token)
    expect(url).not.toContain(NEW_PASSWORD)
  }
  for (const line of seen.console) {
    expect(line).not.toContain(token)
    expect(line).not.toContain(NEW_PASSWORD)
  }
  expect(await page.content()).not.toContain(token)
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0])

  // A used link is the one generic answer.
  await page.goto(link)
  await expect(page).toHaveURL('/auth/reset')
  await setPassword(page, 'e2e-only-another-new-password')
  const refused = page.getByRole('heading', { level: 1, name: 'Reset link not available' })
  await expect(refused).toBeFocused()
  await expect(page.getByText(UNUSABLE)).toBeVisible()
  await expect(page.getByLabel('New password', { exact: true })).toHaveCount(0)

  expect(await canSignIn(browser, email, identity.password)).toBe(false)
  expect(await canSignIn(browser, email, NEW_PASSWORD)).toBe(true)
  await page.getByRole('link', { name: 'Sign in' }).last().click()
  await expect(page).toHaveURL('/auth/sign-in')
})

test('a reset in a signed-in browser shows it signed out, and leaves the event intent in place', async ({ page, request }) => {
  const email = account(27)
  await page.goto('/auth/sign-in?intent=academy.event.register&slug=risk-weekend')
  await expect(page).toHaveURL('/auth/sign-in')
  const intent = await page.evaluate(() => localStorage.getItem('wolvstreet.intent'))
  expect(intent).not.toBeNull()
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill(identity.password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page).not.toHaveURL('/auth/sign-in')
  const signedIn = await page.evaluate(() => localStorage.getItem('wolvstreet.intent'))

  await page.goto('/auth/forgot')
  await page.getByLabel('Email').fill(email)
  await page.getByRole('button', { name: 'Request reset link' }).click()
  await expect(page.getByRole('status')).toContainText('Request received.')
  await expect(page.getByRole('link', { name: 'Sign in' }).first()).toBeVisible()
  await page.goto(await resetLink(request, email))
  await setPassword(page, NEW_PASSWORD)
  await expect(page.getByRole('heading', { level: 1, name: 'Password reset' })).toBeFocused()

  // The session view follows the cleared cookie: the header offers sign-in.
  await expect(page.locator('.ws-app-header .ws-app-signin')).toBeVisible()
  expect((await page.request.get('/api/v1/auth/me')).status()).toBe(401)
  await expect(page).toHaveURL('/auth/reset')
  expect(await page.evaluate(() => localStorage.getItem('wolvstreet.intent'))).toBe(signedIn) // neither read nor changed
})

test('a link the page cannot use is never sent, and shows the same answer as a refused one', async ({ page }) => {
  const seen = watch(page)
  for (const path of ['/auth/reset', `/auth/reset?token=${UNUSED_TOKEN}`, '/auth/reset#token=has%20space', `/auth/reset#token=${'a'.repeat(129)}`, `/auth/reset#token=${UNUSED_TOKEN}&token=x`]) {
    await page.goto(path)
    await expect(page.getByRole('heading', { level: 1, name: 'Reset link not available' }), path).toBeVisible()
    await expect(page.getByText(UNUSABLE)).toBeVisible()
    await expect(page.getByLabel('New password', { exact: true })).toHaveCount(0)
    expect(await page.evaluate(() => location.hash)).toBe('')
  }
  // A reload after the page has read a link cannot use it again.
  await page.goto(`/auth/reset#token=${UNUSED_TOKEN}`)
  await expect(page.getByLabel('New password', { exact: true })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('heading', { level: 1, name: 'Reset link not available' })).toBeVisible()
  expect(seen.completions).toBe(0)

  // The real backend: a well-formed token no identity holds.
  await page.goto(`/auth/reset#token=${UNUSED_TOKEN}`)
  await setPassword(page, NEW_PASSWORD)
  await expect(page.getByRole('heading', { level: 1, name: 'Reset link not available' })).toBeFocused()
  await expect(page.getByText(UNUSABLE)).toBeVisible()
  expect(seen.completions).toBe(1)
  await page.getByRole('link', { name: 'Request a new reset link' }).click()
  await expect(page).toHaveURL('/auth/forgot')
})

test('a link opened while the page is showing replaces the one it held', async ({ page }) => {
  let sent = null
  await page.route(COMPLETE, route => { sent = route.request().postDataJSON().token; route.fulfill({ status: 204 }) })
  await page.goto('/auth/reset')
  await expect(page.getByRole('heading', { level: 1, name: 'Reset link not available' })).toBeVisible()
  await page.evaluate(() => { location.hash = '#token=e2e-first-link-token' }) // same document, new fragment
  await expect(page.getByLabel('New password', { exact: true })).toBeVisible()
  await expect(page).toHaveURL('/auth/reset')
  await page.evaluate(() => { location.hash = '#token=e2e-second-link-token' })
  await expect(page).toHaveURL('/auth/reset')
  await setPassword(page, NEW_PASSWORD)
  await expect(page.getByRole('heading', { level: 1, name: 'Password reset' })).toBeFocused()
  expect(sent).toBe('e2e-second-link-token')
})

test('a throttle waits only for a stated Retry-After, keeps the link and never retries by itself', async ({ page }) => {
  const seen = watch(page)
  await page.route(COMPLETE, route => route.fulfill({
    status: 429, headers: { 'Retry-After': '30' },
    json: { detail: { code: 'password_reset_throttled', message: 'Too many attempts. Try again later.' } },
  }))
  await page.goto(`/auth/reset#token=${UNUSED_TOKEN}`)
  await setPassword(page, NEW_PASSWORD)
  await expect(page.locator('.ws-form-error')).toContainText('Too many password reset attempts from this connection. Your password has not been changed. Try again when the timer ends.')
  await expect(page.locator('.ws-form-error')).toBeFocused()
  await expect(page.getByText(/^Try again in \d+ s$/)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Set new password' })).toBeDisabled()
  await page.waitForTimeout(1_500)
  expect(seen.completions).toBe(1)

  await page.unroute(COMPLETE)
  await page.route(COMPLETE, route => route.fulfill({
    status: 429, headers: { 'Retry-After': 'soon' },
    json: { detail: { code: 'password_reset_throttled', message: 'Too many attempts. Try again later.' } },
  }))
  await page.goto(`/auth/reset#token=${UNUSED_TOKEN}`)
  await setPassword(page, NEW_PASSWORD)
  await expect(page.locator('.ws-form-error')).toContainText('Wait a few minutes, then try again.')
  await expect(page.getByText(/^Try again in \d+ s$/)).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Set new password' })).toBeEnabled()
})

test('a lost answer is unconfirmed, keeps the link and the form, and is not retried', async ({ page }) => {
  const seen = watch(page)
  await page.goto(`/auth/reset#token=${UNUSED_TOKEN}`)
  for (const answer of [route => route.fulfill({ status: 502, body: 'Bad gateway' }), route => route.abort('connectionreset')]) {
    await page.unroute(COMPLETE)
    await page.route(COMPLETE, answer)
    await setPassword(page, NEW_PASSWORD)
    const message = page.locator('.ws-form-error')
    await expect(message).toContainText('WOLVSTREET could not confirm whether your new password was set.')
    await expect(message).not.toContainText(/has not been changed|has been reset/i)
    await expect(message).toBeFocused()
    await expect(page.getByRole('button', { name: 'Set new password' })).toBeEnabled()
  }
  await page.waitForTimeout(1_000)
  expect(seen.completions).toBe(2)
  await expect(page).toHaveURL('/auth/reset')
})

test('the request page: a throttle, an outage and an origin refusal say nothing about the address', async ({ page }) => {
  await page.goto('/auth/forgot')
  for (const [answer, words] of [
    [route => route.fulfill({ status: 429, headers: { 'Retry-After': '20' }, json: { detail: { code: 'password_reset_request_throttled', message: 'x' } } }), 'Too many requests from this connection. Try again when the timer ends.'],
    [route => route.abort('connectionreset'), 'WOLVSTREET could not be reached.'],
    [route => route.fulfill({ status: 403, json: { detail: { code: 'request_origin_rejected', message: 'x' } } }), 'Password reset is not available right now.'],
  ]) {
    await page.unroute(REQUEST)
    await page.route(REQUEST, answer)
    await page.goto('/auth/forgot')
    await page.getByLabel('Email').fill(account(28))
    await page.getByRole('button', { name: 'Request reset link' }).click()
    await expect(page.locator('.ws-form-error')).toContainText(words)
    await expect(page.locator('.ws-form-error')).toBeFocused()
    await expect(page.getByRole('status')).toBeHidden()
  }
})

test('both pages work with the keyboard alone and fit a 320px screen', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 800 })
  await page.route(REQUEST, route => route.fulfill({ status: 202, json: {} }))
  await page.goto('/auth/forgot')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  await page.getByLabel('Email').focus()
  await page.keyboard.type('someone@example.com')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('button', { name: 'Request reset link' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('status')).toContainText('Request received.')

  await page.route(COMPLETE, route => route.fulfill({ status: 204 }))
  await page.goto(`/auth/reset#token=${UNUSED_TOKEN}`)
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  await page.getByLabel('New password', { exact: true }).focus()
  await page.keyboard.type(NEW_PASSWORD)
  await page.keyboard.press('Tab')
  await expect(page.getByRole('button', { name: 'Set new password' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { level: 1, name: 'Password reset' })).toBeFocused()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: 'Sign in' }).last()).toBeFocused()
})
