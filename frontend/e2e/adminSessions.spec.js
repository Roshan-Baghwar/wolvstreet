import { expect, test } from '@playwright/test'
import admin from './admin.json' with { type: 'json' }
import identity from './identity.json' with { type: 'json' }

// Issue #106 Milestone B-2a: sessions and the registration window in the
// admin console, against the real API. The browser runs in Pacific/Auckland,
// deliberately unlike every event zone, so a time read in the browser's own
// zone would be caught. Stored instants are read back through the admin API.
// Interception only stands in for refusals and lost answers.

test.use({ timezoneId: 'Pacific/Auckland' })

const API = '/api/v1/academy/admin'
let sequence = 0
const uniqueSlug = tag => `e2e-b2a-${tag}-${Date.now().toString(36)}-${(sequence += 1)}`

async function signIn(page) {
  await page.goto('/auth/sign-in')
  await page.getByLabel('Email', { exact: true }).fill(admin.sessions_admin_email)
  await page.getByLabel('Password', { exact: true }).fill(identity.password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page).toHaveURL('/account')
}

// A draft in `zone`; returns its id.
async function createDraft(page, { zone = 'Asia/Kolkata', title = 'E2E Sessions Draft' } = {}) {
  await page.goto('/admin/academy/events/new')
  await page.getByLabel('Title').fill(title)
  await page.getByLabel('Slug').fill(uniqueSlug('event'))
  await page.getByLabel('Event type').selectOption('workshop')
  await page.getByLabel('Delivery').selectOption('online')
  await page.getByLabel('Timezone').selectOption(zone)
  await page.getByRole('button', { name: 'Create draft event' }).click()
  await expect(page.getByRole('status')).toHaveText('Event created as a draft.')
  return new URL(page.url()).pathname.split('/').pop()
}

async function addSession(page, eventId, { title, starts, ends }) {
  await page.goto(`/admin/academy/events/${eventId}/sessions/new`)
  if (title) await page.getByLabel('Title').fill(title)
  await page.getByLabel('Starts').fill(starts)
  await page.getByLabel('Ends').fill(ends)
  await page.getByRole('button', { name: 'Add session' }).click()
}

async function sessionsOf(page, eventId) {
  const answer = await page.request.get(`${API}/events/${eventId}/sessions`)
  expect(answer.status()).toBe(200)
  return answer.json()
}

function countRequests(page, method, fragment) {
  const counter = { count: 0 }
  page.on('request', request => {
    if (request.method() === method && new URL(request.url()).pathname.includes(fragment)) counter.count += 1
  })
  return counter
}

const sessionItem = (page, name) => page.locator('.ws-admin-session').filter({ has: page.getByRole('heading', { level: 3, name }) })

test('a session entered in Asia/Kolkata is stored as the exact instant, shown in the event zone, rescheduled, cancelled and completed', async ({ page }) => {
  expect(await page.evaluate(() => Intl.DateTimeFormat().resolvedOptions().timeZone)).toBe('Pacific/Auckland')
  await signIn(page)
  const eventId = await createDraft(page)
  await addSession(page, eventId, { title: 'Opening', starts: '2026-11-18T10:00', ends: '2026-11-18T12:00' })
  await expect(page).toHaveURL(`/admin/academy/events/${eventId}`)
  await expect(page.getByRole('status')).toHaveText('Session added.')
  let [stored] = await sessionsOf(page, eventId)
  expect([stored.starts_at, stored.ends_at]).toEqual(['2026-11-18T04:30:00', '2026-11-18T06:30:00'])
  const opening = sessionItem(page, 'Opening')
  await expect(opening).toContainText('Wed 18 Nov 2026, 10:00 GMT+5:30 – Wed 18 Nov 2026, 12:00 GMT+5:30')
  await expect(opening).toContainText('Times in Asia/Kolkata')

  // Reschedule: only the changed time is sent.
  await opening.getByRole('link', { name: 'Edit Opening' }).click()
  await expect(page.getByLabel('Starts')).toHaveValue('2026-11-18T10:00')
  await page.getByLabel('Starts').fill('2026-11-18T10:30')
  const patch = page.waitForRequest(request => request.method() === 'PATCH')
  await page.getByRole('button', { name: 'Save changes' }).click()
  expect((await patch).postDataJSON()).toEqual({ starts_at: '2026-11-18T05:00:00Z' })
  await expect(page.getByRole('status')).toHaveText('Session changes saved.')
  ;[stored] = await sessionsOf(page, eventId)
  expect(stored.starts_at).toBe('2026-11-18T05:00:00')

  // Cancel with a reason: the session only; the event stays a draft.
  await sessionItem(page, 'Opening').getByRole('button', { name: 'Cancel Opening' }).click()
  await expect(page.getByRole('heading', { level: 4, name: 'Cancel Opening?' })).toBeFocused()
  await page.getByRole('button', { name: 'Cancel session' }).click()
  await expect(page.getByLabel('Reason')).toHaveAttribute('aria-invalid', 'true')
  await page.getByLabel('Reason').fill('Speaker unavailable')
  await page.getByRole('button', { name: 'Cancel session' }).click()
  await expect(page.getByRole('status')).toHaveText('Session cancelled. The event is unchanged.')
  await expect(sessionItem(page, 'Opening')).toContainText('Cancellation reasonSpeaker unavailable')
  await expect(sessionItem(page, 'Opening').getByRole('link', { name: 'Edit Opening' })).toHaveCount(0)
  await expect(page.locator('.ws-facts')).toContainText('StatusDraft')
  expect((await (await page.request.get(`${API}/events/${eventId}`)).json()).status).toBe('draft')

  // Complete a session that has not ended: warned, confirmed, completed.
  await addSession(page, eventId, { title: 'Follow-up', starts: '2026-11-25T10:00', ends: '2026-11-25T12:00' })
  await sessionItem(page, 'Follow-up').getByRole('button', { name: 'Mark Follow-up completed' }).click()
  await expect(page.getByText('This session is scheduled to end at Wed 25 Nov 2026, 12:00 GMT+5:30 (Asia/Kolkata). Confirming marks it completed now.')).toBeVisible()
  await page.getByRole('button', { name: 'Mark completed', exact: true }).click()
  await expect(page.getByRole('status')).toHaveText('Session marked completed.')
  await expect(sessionItem(page, 'Follow-up')).toContainText('StatusCompleted')
  // A completed session keeps its times.
  await sessionItem(page, 'Follow-up').getByRole('link', { name: 'Edit Follow-up' }).click()
  await expect(page.getByLabel('Starts')).toBeDisabled()
})

test('a follow-up session on the published admin event shows in the event zone', async ({ page }) => {
  await signIn(page)
  await page.goto('/admin/academy/events?status=published')
  await page.getByRole('link', { name: admin.event.title }).click()
  const eventId = new URL(page.url()).pathname.split('/').pop()
  const title = `Follow-up ${Date.now().toString(36)}`
  await addSession(page, eventId, { title, starts: '2026-12-02T18:00', ends: '2026-12-02T19:30' })
  await expect(page.getByRole('status')).toHaveText('Session added.')
  await expect(sessionItem(page, title)).toContainText('Wed 2 Dec 2026, 18:00 GMT+5:30 – Wed 2 Dec 2026, 19:30 GMT+5:30')
  const stored = (await sessionsOf(page, eventId)).find(session => session.title === title)
  expect(stored.starts_at).toBe('2026-12-02T12:30:00')
  await expect(page.locator('.ws-facts')).toContainText('StatusPublished')
})

test('a DST gap is refused before any request; an overlap needs an explicit choice, and the chosen instant is stored', async ({ page }) => {
  await signIn(page)
  const eventId = await createDraft(page, { zone: 'America/New_York', title: 'E2E New York Draft' })
  const posts = countRequests(page, 'POST', '/sessions')
  await page.goto(`/admin/academy/events/${eventId}/sessions/new`)
  await expect(page.getByText('Time in America/New_York').first()).toBeVisible()
  await page.getByLabel('Starts').fill('2026-03-08T02:30')
  await page.getByLabel('Ends').fill('2026-03-08T04:00')
  await expect(page.getByText('02:30 on Sun 8 Mar 2026 doesn’t exist in America/New_York: the clocks go forward then. Choose another time.')).toBeVisible()
  await page.getByRole('button', { name: 'Add session' }).click()
  await expect(page.locator('.ws-form-error')).toBeFocused()
  expect(posts.count).toBe(0)

  await page.getByLabel('Starts').fill('2026-11-01T01:30')
  await page.getByLabel('Ends').fill('2026-11-01T03:00')
  const first = page.getByLabel('Sun 1 Nov 2026, 01:30 GMT-4, the first occurrence (05:30 UTC)')
  const second = page.getByLabel('Sun 1 Nov 2026, 01:30 GMT-5, the second occurrence (06:30 UTC)')
  await expect(first).not.toBeChecked()
  await expect(second).not.toBeChecked()
  await page.getByRole('button', { name: 'Add session' }).click()
  await expect(page.getByText('This time occurs twice: choose which one.')).toBeVisible()
  expect(posts.count).toBe(0)
  await second.check()
  await page.getByRole('button', { name: 'Add session' }).click()
  await expect(page.getByRole('status')).toHaveText('Session added.')
  expect(posts.count).toBe(1)
  const [stored] = await sessionsOf(page, eventId)
  expect([stored.starts_at, stored.ends_at]).toEqual(['2026-11-01T06:30:00', '2026-11-01T08:00:00'])
})

test('the registration window: set in the event zone, then one bound cleared with an explicit null', async ({ page }) => {
  await signIn(page)
  const eventId = await createDraft(page)
  await page.goto(`/admin/academy/events/${eventId}/edit`)
  await expect(page.getByText('Time in Asia/Kolkata').first()).toBeVisible()
  await page.getByLabel('Registration opens').fill('2026-11-10T09:00')
  await page.getByLabel('Registration closes').fill('2026-11-17T21:00')
  let patch = page.waitForRequest(request => request.method() === 'PATCH')
  await page.getByRole('button', { name: 'Save changes' }).click()
  expect((await patch).postDataJSON()).toEqual({ registration_opens_at: '2026-11-10T03:30:00Z', registration_closes_at: '2026-11-17T15:30:00Z' })
  await expect(page.locator('.ws-facts')).toContainText('Registration opensTue 10 Nov 2026, 09:00 GMT+5:30')

  await page.getByRole('link', { name: 'Edit event' }).click()
  await expect(page.getByLabel('Registration opens')).toHaveValue('2026-11-10T09:00')
  await page.getByLabel('Registration opens').fill('')
  patch = page.waitForRequest(request => request.method() === 'PATCH')
  await page.getByRole('button', { name: 'Save changes' }).click()
  expect((await patch).postDataJSON()).toEqual({ registration_opens_at: null })
  await expect(page.locator('.ws-facts')).toContainText('Registration opensAt publication')
  const stored = await (await page.request.get(`${API}/events/${eventId}`)).json()
  expect([stored.registration_opens_at, stored.registration_closes_at]).toEqual([null, '2026-11-17T15:30:00'])
})

test('session refusals and lost answers: stated, sent once, never retried', async ({ page }) => {
  await signIn(page)
  const eventId = await createDraft(page)
  await addSession(page, eventId, { title: 'Refusals', starts: '2026-11-20T10:00', ends: '2026-11-20T11:00' })
  await expect(page.getByRole('status')).toHaveText('Session added.')
  const [session] = await sessionsOf(page, eventId)

  // A refused reschedule (as when attendance exists): the reason and a reload.
  const patches = countRequests(page, 'PATCH', '/sessions/')
  await page.route(`**${API}/sessions/*`, route => (route.request().method() === 'PATCH'
    ? route.fulfill({ status: 409, json: { detail: { code: 'academy_session_not_editable', message: 'x' } } })
    : route.fallback()))
  await page.goto(`/admin/academy/sessions/${session.id}/edit`)
  await page.getByLabel('Starts').fill('2026-11-20T10:30')
  await page.getByRole('button', { name: 'Save changes' }).click()
  await expect(page.locator('.ws-form-error')).toContainText('a session can be rescheduled only while it is scheduled and before attendance is recorded')
  await expect(page.getByRole('button', { name: 'Reload the session' })).toBeVisible()
  expect(patches.count).toBe(1)
  await page.unrouteAll({ behavior: 'wait' })

  // A lost answer to a cancel: the outcome is unknown; one request only.
  const cancels = countRequests(page, 'POST', '/cancel')
  await page.route(`**${API}/sessions/*/cancel`, route => route.fulfill({ status: 502, body: 'Bad Gateway' }))
  await page.goto(`/admin/academy/events/${eventId}`)
  await sessionItem(page, 'Refusals').getByRole('button', { name: 'Cancel Refusals' }).click()
  await page.getByLabel('Reason').fill('Testing a lost answer')
  await page.getByRole('button', { name: 'Cancel session' }).click()
  await expect(page.locator('.ws-form-error')).toContainText('the outcome is unknown')
  await expect(page.getByRole('button', { name: 'Reload the sessions' })).toBeVisible()
  await page.waitForTimeout(1000)
  expect(cancels.count).toBe(1)
  await page.unrouteAll({ behavior: 'wait' })

  // No answer at all to a completion: the same, once.
  const completes = countRequests(page, 'POST', '/complete')
  await page.route(`**${API}/sessions/*/complete`, route => route.abort('connectionreset'))
  await page.goto(`/admin/academy/events/${eventId}`)
  await sessionItem(page, 'Refusals').getByRole('button', { name: 'Mark Refusals completed' }).click()
  await page.getByRole('button', { name: 'Mark completed', exact: true }).click()
  await expect(page.locator('.ws-form-error')).toContainText('the outcome is unknown')
  await page.waitForTimeout(1000)
  expect(completes.count).toBe(1)
  await page.unrouteAll({ behavior: 'wait' })
  await page.getByRole('button', { name: 'Reload the sessions' }).click()
  await expect(sessionItem(page, 'Refusals')).toContainText('StatusScheduled')
})

// Stored by a non-browser client: the backend accepts any 1–64 character
// timezone, so a zone this browser does not know is reachable by contract.
const ORIGIN = { Origin: 'http://localhost:5174' }

test('a session stored with a timezone this browser does not know: stated in UTC, metadata editable, times never sent', async ({ page }) => {
  await signIn(page)
  const eventId = await createDraft(page)
  const created = await page.request.post(`${API}/events/${eventId}/sessions`, {
    headers: ORIGIN,
    data: { title: 'Elsewhere', timezone: 'Mars/Base', starts_at: '2026-11-19T04:30:00Z', ends_at: '2026-11-19T06:30:00Z', delivery_mode: 'online' },
  })
  expect(created.status()).toBe(201)
  const session = await created.json()

  await page.goto(`/admin/academy/events/${eventId}`)
  const item = sessionItem(page, 'Elsewhere')
  await expect(item).toContainText('Thu 19 Nov 2026, 04:30 UTC – Thu 19 Nov 2026, 06:30 UTC')
  await expect(item).toContainText('Times shown in UTC: Mars/Base isn’t a timezone this browser knows')

  await item.getByRole('link', { name: 'Edit Elsewhere' }).click()
  await expect(page.getByText('This session’s timezone, Mars/Base, isn’t one this browser knows, so its times can’t be shown or changed here')).toBeVisible()
  await expect(page.locator('input[type="datetime-local"]')).toHaveCount(0)
  await expect(page.getByText('Stored as Thu 19 Nov 2026, 04:30 UTC. Kept as it is.')).toBeVisible()
  await page.getByLabel('Title').fill('Elsewhere, renamed')
  const patch = page.waitForRequest(request => request.method() === 'PATCH')
  await page.getByRole('button', { name: 'Save changes' }).click()
  expect((await patch).postDataJSON()).toEqual({ title: 'Elsewhere, renamed' })
  await expect(page.getByRole('status')).toHaveText('Session changes saved.')
  const stored = await (await page.request.get(`${API}/sessions/${session.id}`)).json()
  expect([stored.starts_at, stored.ends_at, stored.timezone]).toEqual(['2026-11-19T04:30:00', '2026-11-19T06:30:00', 'Mars/Base'])
})

test('an event stored with a timezone this browser does not know: no session times can be entered, the window is kept', async ({ page }) => {
  await signIn(page)
  const created = await page.request.post(`${API}/events`, {
    headers: ORIGIN,
    data: { slug: uniqueSlug('mars'), title: 'E2E Unknown Zone', event_type: 'workshop', delivery_mode: 'online', timezone: 'Mars/Base', registration_opens_at: '2026-11-10T03:30:00Z' },
  })
  expect(created.status()).toBe(201)
  const event = await created.json()
  const posts = countRequests(page, 'POST', '/sessions')
  await page.goto(`/admin/academy/events/${event.id}/sessions/new`)
  await expect(page.getByText('This event’s timezone, Mars/Base, isn’t one this browser knows, so session times can’t be entered here. Nothing has been changed.')).toBeVisible()
  await expect(page.locator('form')).toHaveCount(0)

  await page.goto(`/admin/academy/events/${event.id}/edit`)
  await expect(page.locator('input[type="datetime-local"]')).toHaveCount(0)
  await expect(page.getByText('Stored as Tue 10 Nov 2026, 03:30 UTC. Kept as it is.')).toBeVisible()
  await page.getByLabel('Title').fill('E2E Unknown Zone, renamed')
  const patch = page.waitForRequest(request => request.method() === 'PATCH')
  await page.getByRole('button', { name: 'Save changes' }).click()
  expect((await patch).postDataJSON()).toEqual({ title: 'E2E Unknown Zone, renamed' })
  const stored = await (await page.request.get(`${API}/events/${event.id}`)).json()
  expect([stored.timezone, stored.registration_opens_at]).toEqual(['Mars/Base', '2026-11-10T03:30:00'])
  expect(posts.count).toBe(0)
})
