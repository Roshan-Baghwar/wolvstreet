import { expect, test } from '@playwright/test'
import academy from './academy.json' with { type: 'json' }
import admin from './admin.json' with { type: 'json' }
import identity from './identity.json' with { type: 'json' }

// Issue #106 Milestone B-1: the ADMIN-only Academy admin console against the
// real API (e2e/backend.py seeds an ADMIN and a STAFF-only account). Every
// save that succeeds is the backend's own; interception only stands in for
// refusals impractical to cause for real (an origin rejection, a role revoked
// mid-session, a server error, a concurrent state change). Routes are set
// before the navigation they affect, never while its requests are in flight.

const ADMIN_API = '/api/v1/academy/admin/'
let sequence = 0
const uniqueSlug = tag => `e2e-admin-${tag}-${Date.now().toString(36)}-${(sequence += 1)}`

async function signIn(page, email) {
  await page.goto('/auth/sign-in')
  await page.getByLabel('Email', { exact: true }).fill(email)
  await page.getByLabel('Password', { exact: true }).fill(identity.password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page).toHaveURL('/account')
}

function countAdminRequests(page) {
  const counter = { all: 0, posts: 0, patches: 0 }
  page.on('request', request => {
    if (!new URL(request.url()).pathname.startsWith(ADMIN_API)) return
    counter.all += 1
    if (request.method() === 'POST') counter.posts += 1
    if (request.method() === 'PATCH') counter.patches += 1
  })
  return counter
}

async function createDraft(page, slug, title = 'E2E Admin Draft') {
  await page.goto('/admin/academy/events/new')
  await page.getByLabel('Title').fill(title)
  await page.getByLabel('Slug').fill(slug)
  await page.getByLabel('Event type').selectOption('workshop')
  await page.getByLabel('Delivery').selectOption('online')
  await page.getByRole('button', { name: 'Create draft event' }).click()
}

const publishedRow = page => page.getByRole('link', { name: admin.event.title })

test('anonymous: /admin → sign in → /account → Academy admin → the event list', async ({ page }) => {
  await page.goto('/admin')
  await expect(page).toHaveURL('/auth/sign-in')
  await page.getByLabel('Email', { exact: true }).fill(admin.admin_email)
  await page.getByLabel('Password', { exact: true }).fill(identity.password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page).toHaveURL('/account') // no return intent: the D-18 registry stays closed
  // Your WOLVSTREET (Issue #130): the admin link follows the four environments
  // and, since D-2 (Issue #132), the Academy events section's empty state,
  // and, since G-1 (Issue #134), Change password.
  await page.locator('#main').focus()
  const explore = page.getByRole('region', { name: 'Explore WOLVSTREET' })
  const events = page.getByRole('region', { name: 'Your Academy events' })
  for (const link of [
    ...['Explore Academy', 'Explore Lab', 'Explore Floor', 'Explore Mind'].map(name => explore.getByRole('link', { name })),
    events.getByRole('link', { name: 'Explore Academy' }),
    page.getByRole('link', { name: 'Change password' }),
    page.getByRole('link', { name: 'Academy admin' }),
  ]) {
    await page.keyboard.press('Tab')
    await expect(link).toBeFocused()
  }
  await page.getByRole('link', { name: 'Academy admin' }).click()
  await expect(page).toHaveURL('/admin/academy/events')
  await expect(page.getByRole('heading', { level: 1, name: 'Events' })).toBeVisible()
  await expect(page.getByRole('navigation', { name: 'Admin' }).getByRole('link', { name: 'Events' })).toHaveAttribute('aria-current', 'page')
  await expect(publishedRow(page)).toBeVisible()
  await page.getByRole('navigation', { name: 'Filter events by status' }).getByRole('link', { name: 'Draft' }).click()
  await expect(page).toHaveURL('/admin/academy/events?status=draft')
  await expect(publishedRow(page)).toHaveCount(0)

  await page.goto('/admin/nothing-here')
  await expect(page.getByRole('heading', { level: 1, name: 'Not found' })).toBeVisible()
  await expect(page.getByText('This admin page does not exist.')).toBeVisible()
  await expect(page.getByRole('navigation', { name: 'Admin' })).toBeVisible() // inside the console, not the public site
})

for (const [who, email] of [['STAFF-only', admin.staff_email], ['role-less', academy.operator_email]]) {
  test(`${who}: a neutral state, no Academy admin link and no admin API call`, async ({ page }) => {
    const calls = countAdminRequests(page)
    await signIn(page, email)
    await expect(page.getByRole('link', { name: 'Academy admin' })).toHaveCount(0)
    for (const path of ['/admin', '/admin/academy/events', '/admin/academy/events/new', '/admin/nothing-here']) {
      await page.goto(path)
      await expect(page.getByRole('heading', { level: 1, name: 'Not available' })).toBeVisible()
      await expect(page.getByText('This area isn’t available to your account.')).toBeVisible()
      await expect(page.getByRole('navigation', { name: 'Admin' })).toHaveCount(0)
    }
    await page.getByRole('link', { name: 'Your WOLVSTREET' }).click()
    await expect(page).toHaveURL('/account')
    expect(calls.all).toBe(0)
    // The server is the boundary either way.
    expect((await page.request.get(`${ADMIN_API}events`)).status()).toBe(403)
  })
}

test('admin: create a draft, edit it, and a duplicate slug is refused on the field', async ({ page }) => {
  await signIn(page, admin.admin_email)
  const slug = uniqueSlug('draft')
  await createDraft(page, slug)
  await expect(page.getByRole('status')).toHaveText('Event created as a draft.')
  await expect(page.getByRole('heading', { level: 1, name: 'E2E Admin Draft' })).toBeFocused()
  const facts = page.locator('.ws-facts')
  await expect(facts).toContainText('StatusDraft')
  await expect(facts).toContainText(`Slug${slug}`)
  await expect(facts).toContainText('TimezoneAsia/Kolkata')
  await expect(facts).toContainText('CapacityUnlimited')
  await expect(facts).toContainText('Registration opensAt publication')
  await expect(facts).toContainText('Registration closesWhen the first session starts')
  // A draft without sessions cannot be published yet (B-2b), and has nothing to cancel or complete.
  await expect(page.getByRole('button', { name: 'Publish event' })).toBeDisabled()
  await expect(page.getByRole('button', { name: /cancel|complete/i })).toHaveCount(0)

  await page.getByRole('link', { name: 'Edit event' }).click()
  await page.getByRole('button', { name: 'Save changes' }).click()
  await expect(page.getByRole('status')).toHaveText('Nothing has changed, so nothing was saved.')
  await page.getByLabel('Title').fill('E2E Admin Draft, renamed')
  await page.getByLabel('Capacity').fill('12')
  const patch = page.waitForRequest(request => request.method() === 'PATCH')
  await page.getByRole('button', { name: 'Save changes' }).click()
  expect((await patch).postDataJSON()).toEqual({ title: 'E2E Admin Draft, renamed', capacity: 12 }) // only what changed
  await expect(page.getByRole('status')).toHaveText('Changes saved.')
  await expect(page.locator('.ws-facts')).toContainText('Capacity12 places')

  await createDraft(page, slug, 'E2E Admin Duplicate')
  await expect(page.locator('.ws-form-error')).toBeFocused()
  await expect(page.locator('.ws-form-error')).toContainText('Another event already uses this slug.')
  await expect(page.getByLabel('Slug')).toHaveAttribute('aria-invalid', 'true')
  await expect(page).toHaveURL('/admin/academy/events/new')
})

test('admin: a published event keeps its slug and timezone; coverage is online-only and round-trips', async ({ page }) => {
  await signIn(page, admin.admin_email)
  await page.goto('/admin/academy/events?status=published')
  await publishedRow(page).click()
  await page.getByRole('link', { name: 'Edit event' }).click()
  await expect(page.getByLabel('Slug')).toBeDisabled()
  await expect(page.getByLabel('Slug')).toHaveValue(admin.event.slug)
  await expect(page.getByLabel('Timezone')).toBeDisabled()
  await expect(page.getByLabel('Timezone')).toHaveValue('Asia/Kolkata')
  const coverage = page.getByLabel('Covered by the Academy participation policy')
  await expect(coverage).toBeChecked()

  await page.getByLabel('Delivery').selectOption('physical')
  await expect(coverage).toBeDisabled()
  await expect(coverage).not.toBeChecked()
  await expect(page.getByRole('status')).toHaveText('This event will no longer be covered when you save, because it will not be online.')
  await page.getByLabel('Delivery').selectOption('online')
  await expect(coverage).toBeEnabled()

  await coverage.uncheck()
  const off = page.waitForRequest(request => request.method() === 'PATCH')
  await page.getByRole('button', { name: 'Save changes' }).click()
  expect((await off).postDataJSON()).toEqual({ participation_policy: null }) // never the slug or timezone
  await expect(page.locator('.ws-facts')).toContainText('CoverageNot covered')

  await page.getByRole('link', { name: 'Edit event' }).click()
  await page.getByLabel('Covered by the Academy participation policy').check()
  await page.getByRole('button', { name: 'Save changes' }).click()
  await expect(page.locator('.ws-facts')).toContainText('CoverageCovered by the Academy participation policy')
})

test('admin: refusals are stated, never retried, and a revoked role replaces the console', async ({ page }) => {
  const calls = countAdminRequests(page)
  await signIn(page, admin.admin_email)
  const slug = uniqueSlug('refusals')
  await createDraft(page, slug)
  await expect(page.getByRole('status')).toHaveText('Event created as a draft.')
  const detail = new URL(page.url()).pathname

  // An origin rejection: the form stays, nothing is claimed saved.
  await page.route(`**${ADMIN_API}events/*`, route => (route.request().method() === 'PATCH'
    ? route.fulfill({ status: 403, json: { detail: { code: 'request_origin_rejected', message: 'Request origin rejected.' } } })
    : route.fallback()))
  await page.goto(`${detail}/edit`)
  await page.getByLabel('Title').fill('Never saved')
  await page.getByRole('button', { name: 'Save changes' }).click()
  await expect(page.locator('.ws-form-error')).toContainText('This change couldn’t be sent. Reload the page and try again. Nothing was saved.')
  await expect(page).toHaveURL(`${detail}/edit`)
  await page.unrouteAll({ behavior: 'wait' })

  // A concurrent state change: the reason and a way to reload.
  await page.route(`**${ADMIN_API}events/*`, route => (route.request().method() === 'PATCH'
    ? route.fulfill({ status: 409, json: { detail: { code: 'academy_event_not_editable', message: 'x' } } })
    : route.fallback()))
  await page.goto(`${detail}/edit`)
  await page.getByLabel('Title').fill('Never saved either')
  await page.getByRole('button', { name: 'Save changes' }).click()
  await expect(page.locator('.ws-form-error')).toContainText('can’t be changed this way any more')
  await expect(page.getByRole('button', { name: 'Reload event' })).toBeVisible()
  await page.unrouteAll({ behavior: 'wait' })

  // A server error on create: one request, no automatic retry.
  await page.route(`**${ADMIN_API}events`, route => (route.request().method() === 'POST'
    ? route.fulfill({ status: 500, body: 'Internal Server Error' })
    : route.fallback()))
  const postsBefore = calls.posts
  await createDraft(page, uniqueSlug('unanswered'))
  await expect(page.locator('.ws-form-error')).toContainText('the outcome is unknown')
  await page.waitForTimeout(1000)
  expect(calls.posts - postsBefore).toBe(1)
  await page.unrouteAll({ behavior: 'wait' })

  // The role revoked mid-session: the server's 403 forbidden replaces the console.
  await page.route(`**${ADMIN_API}events/*`, route => route.fulfill({ status: 403, json: { detail: { code: 'forbidden', message: 'Forbidden.' } } }))
  await page.goto(detail)
  await expect(page.getByRole('heading', { level: 1, name: 'Not available' })).toBeVisible()
  await expect(page.getByText('This area isn’t available to your account.')).toBeVisible()
  await expect(page.getByRole('navigation', { name: 'Admin' })).toHaveCount(0)
  await page.unrouteAll({ behavior: 'wait' })

  // Nothing above changed the draft.
  const saved = await (await page.request.get(`${ADMIN_API}events/${detail.split('/').pop()}`)).json()
  expect(saved.title).toBe('E2E Admin Draft')

  // The session ended mid-call: the console re-reads /auth/me, which now says
  // anonymous, and the ordinary sign-in follows.
  let reads = 0
  await page.route('**/api/v1/auth/me', route => ((reads += 1) === 1
    ? route.fallback()
    : route.fulfill({ status: 401, json: { detail: { code: 'authentication_required', message: 'Authentication required.' } } })))
  await page.route(`**${ADMIN_API}events/*`, route => route.fulfill({ status: 401, json: { detail: { code: 'authentication_required', message: 'Authentication required.' } } }))
  await page.goto(detail)
  await expect(page).toHaveURL('/auth/sign-in')
  expect(reads).toBe(2)
  await page.unrouteAll({ behavior: 'wait' })
})
