import { expect, test } from '@playwright/test'
import admin from './admin.json' with { type: 'json' }
import identity from './identity.json' with { type: 'json' }

// G-3B (Issue #142): ADMIN identity lookup, suspend and restore in the
// admin console, against the real API (G-3A). The identities are seeded by
// e2e/backend.py (e2e/admin.json); nothing depends on email. Interception
// only stands in for a lost answer, a refusal of the session or role, and an
// ADMIN-target refusal; the stale (409) journey makes its change for real,
// behind the page.

const API = '/api/v1/admin/identities'
const ORIGIN = { Origin: 'http://localhost:5174' }

async function signIn(page, email = admin.identities_admin_email) {
  await page.goto('/auth/sign-in')
  await page.getByLabel('Email', { exact: true }).fill(email)
  await page.getByLabel('Password', { exact: true }).fill(identity.password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page).toHaveURL('/account')
}

// Every request the page makes to the identity API, as "METHOD path".
function recordRequests(page) {
  const seen = []
  page.on('request', request => {
    const url = new URL(request.url())
    if (url.pathname.startsWith(API)) seen.push({ call: `${request.method()} ${url.pathname}`, url: request.url() })
  })
  return seen
}

async function find(page, address) {
  await page.getByLabel('Email address').fill(address)
  await page.getByRole('button', { name: 'Find identity' }).click()
}

const result = page => page.locator('.ws-admin-identity')
const facts = page => result(page).locator('.ws-facts')
const panel = page => page.locator('.ws-admin-confirm')
const posts = (seen, action) => seen.filter(({ call }) => call.startsWith('POST') && call.endsWith(`/${action}`)).length

test('lookup: exact address in any case and spacing, neutral when unknown, never in a URL; self and ADMIN offer nothing', async ({ page }) => {
  await signIn(page)
  const seen = recordRequests(page)
  await page.goto('/admin')
  await page.getByRole('navigation', { name: 'Admin' }).getByRole('link', { name: 'Identities' }).click()
  await expect(page).toHaveURL('/admin/identities')
  await expect(page.getByRole('heading', { level: 1, name: 'Identities' })).toBeVisible()

  await page.getByRole('button', { name: 'Find identity' }).click()
  await expect(page.getByLabel('Email address')).toHaveAttribute('aria-invalid', 'true')
  expect(seen).toHaveLength(0)

  const mixed = `  ${admin.identities_lifecycle_email.toUpperCase()}  `
  await find(page, mixed)
  await expect(page.getByRole('heading', { level: 2, name: 'E2E Lifecycle Person' })).toBeFocused()
  await expect(facts(page)).toContainText(`Email${admin.identities_lifecycle_email}`)
  await expect(facts(page)).toContainText('StatusActive')
  await expect(facts(page)).toContainText('RolesNone')
  await expect(facts(page)).toContainText(/Email verified\w{3} \d+ \w{3} \d{4}, \d\d:\d\d UTC/)
  await expect(result(page).getByRole('button', { name: 'Suspend identity' })).toBeVisible()

  await find(page, 'e2e.nobody.here@example.com')
  await expect(page.locator('.ws-form-error')).toContainText('No identity has exactly this email address.')
  await expect(result(page)).toHaveCount(0)

  // A prefix is not a search.
  await find(page, admin.identities_lifecycle_email.slice(0, 12))
  await expect(page.locator('.ws-form-error')).toContainText('No identity has exactly this email address.')

  await find(page, admin.identities_admin_email)
  await expect(result(page)).toContainText('This is your own account. Its status can’t be changed here.')
  await expect(result(page).getByRole('button')).toHaveCount(0)

  await find(page, admin.admin_email)
  await expect(facts(page)).toContainText('RolesAdmin')
  await expect(result(page)).toContainText('This account holds the admin role. Its status can’t be changed here.')
  await expect(result(page).getByRole('button')).toHaveCount(0)

  expect(page.url()).toMatch(/\/admin\/identities$/)
  expect(seen.every(({ call }) => call === `POST ${API}/lookup`)).toBe(true)
  for (const { url } of seen) expect(url.toLowerCase()).not.toContain('example.com')
  expect(posts(seen, 'suspend') + posts(seen, 'restore')).toBe(0)
})

test('suspend then restore: real consequences, each sent once; the person is signed out and must sign in again', async ({ page, browser }) => {
  const person = await browser.newContext()
  const personPage = await person.newPage()
  await signIn(personPage, admin.identities_lifecycle_email)
  expect((await personPage.request.get('/api/v1/auth/me')).status()).toBe(200)

  await signIn(page)
  const seen = recordRequests(page)
  await page.goto('/admin/identities')
  await find(page, admin.identities_lifecycle_email)

  // Opened and kept: nothing is sent, focus returns to the button.
  await result(page).getByRole('button', { name: 'Suspend identity' }).click()
  await expect(page.getByRole('heading', { level: 4, name: 'Suspend this identity?' })).toBeFocused()
  await expect(panel(page)).toContainText('They are signed out everywhere at once: every session of this identity ends.')
  await expect(panel(page)).toContainText('Every outstanding password-reset link for this identity stops working.')
  await panel(page).getByRole('button', { name: 'Keep as it is' }).click()
  await expect(result(page).getByRole('button', { name: 'Suspend identity' })).toBeFocused()

  // A slow answer and a double click: one request.
  await page.route(`**${API}/*/suspend`, async route => { await new Promise(done => setTimeout(done, 400)); await route.fallback() })
  await result(page).getByRole('button', { name: 'Suspend identity' }).click()
  await panel(page).getByRole('button', { name: 'Suspend identity' }).dblclick()
  await expect(page.getByRole('status')).toHaveText('Identity suspended. Every session it had has ended.')
  await page.unrouteAll({ behavior: 'wait' })
  expect(posts(seen, 'suspend')).toBe(1)
  await expect(facts(page)).toContainText('StatusSuspended')
  await expect(result(page).getByRole('button', { name: 'Restore identity' })).toBeVisible()
  expect((await personPage.request.get('/api/v1/auth/me')).status()).toBe(401)

  await result(page).getByRole('button', { name: 'Restore identity' }).click()
  await expect(panel(page)).toContainText('Sessions ended by the suspension stay ended, and old reset links stay invalid: they must sign in again.')
  await panel(page).getByRole('button', { name: 'Restore identity' }).dblclick()
  await expect(page.getByRole('status')).toHaveText('Identity restored. They must sign in again.')
  expect(posts(seen, 'restore')).toBe(1)
  await expect(facts(page)).toContainText('StatusActive')

  // The old session stays revoked; a fresh sign-in works.
  expect((await personPage.request.get('/api/v1/auth/me')).status()).toBe(401)
  await person.clearCookies()
  await signIn(personPage, admin.identities_lifecycle_email)
  await person.close()
})

test('409: a change made behind the page is read again at once and explained; an ADMIN-target refusal too', async ({ page }) => {
  await signIn(page)
  const seen = recordRequests(page)
  await page.goto('/admin/identities')
  await find(page, admin.identities_stale_email)
  await expect(facts(page)).toContainText('StatusActive')
  const { id } = await (await page.request.post(`${API}/lookup`, { headers: ORIGIN, data: { email: admin.identities_stale_email } })).json()

  // Suspended behind the page, by the same admin.
  expect((await page.request.post(`${API}/${id}/suspend`, { headers: ORIGIN })).status()).toBe(200)

  await result(page).getByRole('button', { name: 'Suspend identity' }).click()
  await panel(page).getByRole('button', { name: 'Suspend identity' }).click()
  await expect(page.locator('.ws-form-error')).toContainText('This identity’s status had changed, so it wasn’t suspended. Nothing was changed. Its current state is shown.')
  await expect(page.locator('.ws-form-error')).toBeFocused()
  await expect(facts(page)).toContainText('StatusSuspended')
  await expect(result(page).getByRole('button', { name: 'Restore identity' })).toBeVisible()
  expect(posts(seen, 'suspend')).toBe(1)
  expect(seen.filter(({ call }) => call === `GET ${API}/${id}`)).toHaveLength(1)

  // The server refuses an ADMIN target (the role granted since the page
  // loaded): the identity is read again, nothing is retried.
  await page.route(`**${API}/${id}/restore`, route => route.fulfill({ status: 409, json: { detail: { code: 'identity_admin_target', message: 'x' } } }))
  await result(page).getByRole('button', { name: 'Restore identity' }).click()
  await panel(page).getByRole('button', { name: 'Restore identity' }).click()
  await expect(page.locator('.ws-form-error')).toContainText('This action isn’t available for an administrator’s account. Nothing was changed.')
  expect(posts(seen, 'restore')).toBe(1)
  expect(seen.filter(({ call }) => call === `GET ${API}/${id}`)).toHaveLength(2)
  await page.unrouteAll({ behavior: 'wait' })

  // Leave it as found.
  expect((await page.request.post(`${API}/${id}/restore`, { headers: ORIGIN })).status()).toBe(200)
})

test('unknown outcome: stated, never sent again or read by itself; no action until a deliberate reload', async ({ page }) => {
  await signIn(page)
  const seen = recordRequests(page)
  await page.goto('/admin/identities')
  await find(page, admin.identities_lost_email)

  for (const lose of [route => route.abort('connectionreset'), route => route.fulfill({ status: 502, body: 'Bad Gateway' })]) {
    const before = seen.length
    await page.route(`**${API}/*/suspend`, lose)
    await result(page).getByRole('button', { name: 'Suspend identity' }).click()
    await panel(page).getByRole('button', { name: 'Suspend identity' }).click()
    await expect(page.locator('.ws-form-error')).toContainText('The outcome is unknown: the identity may or may not have been suspended. Nothing will be sent again by itself. Reload the identity to check.')
    await expect(result(page)).toContainText('No action is offered until the identity is reloaded and its current state is known.')
    await expect(result(page).getByRole('button', { name: /Suspend|Restore/ })).toHaveCount(0)
    await page.waitForTimeout(1000)
    expect(seen.slice(before).map(({ call }) => call.split(' ')[0])).toEqual(['POST'])
    await page.unrouteAll({ behavior: 'wait' })

    await result(page).getByRole('button', { name: 'Reload the identity' }).click()
    await expect(page.getByRole('heading', { level: 2, name: 'E2E Lost Person' })).toBeFocused()
    await expect(facts(page)).toContainText('StatusActive')
    await expect(result(page).getByRole('button', { name: 'Suspend identity' })).toBeVisible()
    expect(seen.slice(before).map(({ call }) => call.split(' ')[0])).toEqual(['POST', 'GET'])
  }
})

test('an identity no longer found at action time: cleared, no action left, nothing retried', async ({ page }) => {
  await signIn(page)
  const seen = recordRequests(page)
  await page.goto('/admin/identities')
  const notFound = route => route.fulfill({ status: 404, json: { detail: { code: 'identity_not_found', message: 'x' } } })

  // The action itself answers 404.
  await find(page, admin.identities_lost_email)
  await page.route(`**${API}/*/suspend`, notFound)
  await result(page).getByRole('button', { name: 'Suspend identity' }).click()
  await panel(page).getByRole('button', { name: 'Suspend identity' }).click()
  await expect(page.locator('.ws-form-error')).toHaveText('Error: This identity can no longer be found. Nothing was changed. Look it up again by its email address.')
  await expect(page.locator('.ws-form-error')).toBeFocused()
  await expect(result(page)).toHaveCount(0)
  await expect(page.getByRole('button', { name: /Suspend|Restore|Reload/ })).toHaveCount(0)
  await page.waitForTimeout(1000)
  expect(posts(seen, 'suspend')).toBe(1)
  expect(seen.filter(({ call }) => call.startsWith('GET'))).toHaveLength(0)
  await page.unrouteAll({ behavior: 'wait' })

  // A 409 whose re-read answers 404.
  await find(page, admin.identities_lost_email)
  await page.route(`**${API}/*/suspend`, route => route.fulfill({ status: 409, json: { detail: { code: 'identity_invalid_transition', message: 'x' } } }))
  await page.route(/\/api\/v1\/admin\/identities\/[0-9a-f-]{36}$/, notFound)
  await result(page).getByRole('button', { name: 'Suspend identity' }).click()
  await panel(page).getByRole('button', { name: 'Suspend identity' }).click()
  await expect(page.locator('.ws-form-error')).toContainText('This identity can no longer be found.')
  await expect(result(page)).toHaveCount(0)
  await expect(page.getByRole('button', { name: /Suspend|Restore|Reload/ })).toHaveCount(0)
  expect(posts(seen, 'suspend')).toBe(2)
  expect(seen.filter(({ call }) => call.startsWith('GET'))).toHaveLength(1)
  await page.unrouteAll({ behavior: 'wait' })
})

test('access lost mid-session: 403 forbidden replaces the console; 401 is the session’s', async ({ page }) => {
  await signIn(page)
  await page.goto('/admin/identities')
  await find(page, admin.identities_lost_email)
  await page.route(`**${API}/*/suspend`, route => route.fulfill({ status: 403, json: { detail: { code: 'forbidden', message: 'Forbidden.' } } }))
  await result(page).getByRole('button', { name: 'Suspend identity' }).click()
  await panel(page).getByRole('button', { name: 'Suspend identity' }).click()
  await expect(page.getByText('This area isn’t available to your account.')).toBeVisible()
  await expect(page.getByRole('navigation', { name: 'Admin' })).toHaveCount(0)
  await page.unrouteAll({ behavior: 'wait' })

  await page.goto('/admin/identities')
  await page.route(`**${API}/lookup`, route => route.fulfill({ status: 401, json: { detail: { code: 'authentication_required', message: 'x' } } }))
  await page.route('**/api/v1/auth/me', route => route.fulfill({ status: 401, json: { detail: { code: 'authentication_required', message: 'x' } } }))
  await find(page, admin.identities_lost_email)
  await expect(page).toHaveURL('/auth/sign-in')
  await page.unrouteAll({ behavior: 'wait' })
})
