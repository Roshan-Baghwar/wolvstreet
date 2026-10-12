import { expect, test } from '@playwright/test'
import academy from './academy.json' with { type: 'json' }
import admin from './admin.json' with { type: 'json' }
import identity from './identity.json' with { type: 'json' }

// Issue #106 Milestone B-3: the read-only registration roster on an admin
// event page, against the real API, with the browser in Pacific/Auckland.
// The three roster events and their registrations are seeded by
// e2e/backend.py through the real registration services, in the draft
// policy mode (see its seed_roster). Interception only stands in for a
// failing read and a refused role. The refresh test changes a registration,
// so it runs last.

test.use({ timezoneId: 'Pacific/Auckland' })

const API = '/api/v1/academy/admin'
const ORIGIN = { Origin: 'http://localhost:5174' }
const REGISTRATIONS = '**/api/v1/academy/admin/events/*/registrations'
const PERSON = {
  confirmed: 'E2E Roster Confirmed',
  waitlisted: 'E2E Roster Waitlisted',
  requeued: 'E2E Roster Requeued',
  cancelled: 'E2E Roster Cancelled',
}
const WAITLIST = 'Waitlisted · in waitlist order (earliest first)'

async function signIn(page, email = admin.roster_admin_email) {
  await page.goto('/auth/sign-in')
  await page.getByLabel('Email', { exact: true }).fill(email)
  await page.getByLabel('Password', { exact: true }).fill(identity.password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page).toHaveURL('/account')
}

async function adminRead(page, path) {
  const answer = await page.request.get(`${API}${path}`)
  expect(answer.status()).toBe(200)
  return answer.json()
}

async function eventId(page, spec) {
  const events = await adminRead(page, '/events')
  const found = events.find(event => event.slug === spec.slug)
  expect(found, spec.slug).toBeTruthy()
  return found.id
}

const roster = page => page.locator('.ws-admin-roster')
const group = (page, heading) => roster(page).locator('.ws-admin-roster-group').filter({ has: page.getByRole('heading', { level: 3, name: heading, exact: true }) })
const namesIn = locator => locator.getByRole('heading', { level: 4 }).allTextContents()

function countRequests(page, matches) {
  const counter = { count: 0, paths: [] }
  page.on('request', request => {
    const { pathname } = new URL(request.url())
    if (matches(request.method(), pathname)) { counter.count += 1; counter.paths.push(pathname) }
  })
  return counter
}
const isRegistrationsRead = (method, path) => method === 'GET' && /\/academy\/admin\/events\/[^/]+\/registrations$/.test(path)

test('the roster lists exactly the event’s registrations, grouped, with the waitlist in waitlist order', async ({ page }) => {
  await signIn(page)
  const id = await eventId(page, admin.roster_event)
  const all = await adminRead(page, `/events/${id}/registrations`)
  const fifo = await adminRead(page, `/events/${id}/registrations?status=waitlisted`)
  // The fixture's point: the response order and the waitlist order disagree.
  const responseOrder = all.map(r => r.user_full_name)
  expect(responseOrder).toEqual([PERSON.cancelled, PERSON.requeued, PERSON.confirmed, PERSON.waitlisted])
  expect(fifo.map(r => r.user_full_name)).toEqual([PERSON.waitlisted, PERSON.requeued])

  await page.goto(`/admin/academy/events/${id}`)
  await expect(roster(page).getByRole('heading', { level: 2, name: 'Registrations' })).toBeVisible()
  await expect(roster(page)).toContainText('4 registrations: 1 confirmed, 2 waitlisted, 1 cancelled')
  expect(await roster(page).getByRole('heading', { level: 3 }).allTextContents()).toEqual(['Confirmed', WAITLIST, 'Cancelled'])
  expect(await namesIn(group(page, 'Confirmed'))).toEqual([PERSON.confirmed])
  expect(await namesIn(group(page, WAITLIST))).toEqual(fifo.map(r => r.user_full_name))
  expect(await namesIn(group(page, 'Cancelled'))).toEqual([PERSON.cancelled])

  // Every name and email of the response, and nothing else.
  const rows = roster(page).locator('.ws-admin-registration')
  await expect(rows).toHaveCount(all.length)
  for (const registration of all) {
    const row = rows.filter({ has: page.getByRole('heading', { level: 4, name: registration.user_full_name, exact: true }) })
    await expect(row).toContainText(registration.user_email)
    await expect(row).toContainText(`Policy acknowledged: ${academy.policy_version} ·`)
    // F-2: rendered as stored, not in capitals (innerText follows text-transform).
    await expect(row.locator('.ws-admin-registration-meta').last()).toHaveText(new RegExp(`^Policy acknowledged: ${academy.policy_version} ·`), { useInnerText: true })
    await expect(row.locator('.ws-admin-registration-meta').first()).toHaveText(/^First registered /, { useInnerText: true })
    for (const value of [registration.id, registration.user_id, registration.participant_id]) await expect(roster(page)).not.toContainText(value)
  }
  const requeued = rows.filter({ hasText: PERSON.requeued })
  await expect(requeued).toContainText('Waitlisted, no place yet · since')
  await expect(requeued).not.toContainText('Confirmed')
  await expect(rows.filter({ hasText: PERSON.cancelled })).toContainText('Cancelled by the participant ·')

  // The participant's own reason is in the response, never on the page.
  expect(all.find(r => r.user_full_name === PERSON.cancelled).cancellation_reason).toBe(admin.roster_private_reason)
  await expect(page.locator('body')).not.toContainText(admin.roster_private_reason)
  // Read-only: Refresh is the section's only control.
  await expect(roster(page).getByRole('button')).toHaveCount(1)
  await expect(roster(page).getByRole('button', { name: 'Refresh registrations' })).toBeVisible()
  await expect(roster(page).getByRole('link')).toHaveCount(0)
})

test('an event with no registrations says so, with no count', async ({ page }) => {
  await signIn(page)
  const id = await eventId(page, admin.roster_empty_event)
  expect(await adminRead(page, `/events/${id}/registrations`)).toEqual([])
  await page.goto(`/admin/academy/events/${id}`)
  await expect(roster(page)).toContainText('No one is registered for this event.')
  await expect(roster(page)).not.toContainText('registrations:')
  await expect(roster(page).locator('.ws-admin-registration')).toHaveCount(0)
})

test('a failed read is never an empty roster; Try again sends exactly one request', async ({ page }) => {
  await signIn(page)
  const id = await eventId(page, admin.roster_event)
  await page.route(REGISTRATIONS, route => route.fulfill({ status: 500, json: { detail: 'Internal Server Error' } }))
  await page.goto(`/admin/academy/events/${id}`)
  await expect(roster(page)).toContainText('The registrations couldn’t be loaded.')
  await expect(roster(page)).not.toContainText('No one is registered')
  await expect(roster(page)).not.toContainText('registrations:')
  await expect(roster(page).getByRole('button', { name: 'Refresh registrations' })).toHaveCount(0)
  // The rest of the page still works.
  await expect(page.getByRole('heading', { level: 2, name: 'Sessions' })).toBeVisible()
  await expect(page.locator('.ws-admin-lifecycle').getByRole('button', { name: 'Cancel event' })).toBeEnabled()

  await page.unrouteAll({ behavior: 'wait' })
  const reads = countRequests(page, isRegistrationsRead)
  await roster(page).getByRole('button', { name: 'Try again' }).click()
  await expect(roster(page)).toContainText('4 registrations: 1 confirmed, 2 waitlisted, 1 cancelled')
  await page.waitForTimeout(500)
  expect(reads.count).toBe(1)
})

test('a refused role replaces the console and leaves no roster detail on the page', async ({ page }) => {
  await signIn(page)
  const id = await eventId(page, admin.roster_event)
  await page.route(REGISTRATIONS, route => route.fulfill({ status: 403, json: { detail: { code: 'forbidden', message: 'Forbidden.' } } }))
  await page.goto(`/admin/academy/events/${id}`)
  await expect(page.getByRole('heading', { level: 1, name: 'Not available' })).toBeVisible()
  await expect(page.getByRole('navigation', { name: 'Admin' })).toHaveCount(0)
  for (const name of Object.values(PERSON)) await expect(page.locator('body')).not.toContainText(name)
  await expect(page.locator('body')).not.toContainText(admin.roster_confirmed_email)
  await page.unrouteAll({ behavior: 'wait' })
})

test('each roster is its own event’s: the cancelled event lists only its one registration, read-only', async ({ page }) => {
  await signIn(page)
  const id = await eventId(page, admin.roster_cancelled_event)
  const all = await adminRead(page, `/events/${id}/registrations`)
  expect(all.map(r => [r.user_full_name, r.status])).toEqual([[PERSON.confirmed, 'confirmed']])
  await page.goto(`/admin/academy/events/${id}`)
  await expect(page.locator('.ws-admin-lifecycle')).toContainText('This event is cancelled and read-only.')
  await expect(page.getByRole('link', { name: 'Edit event' })).toHaveCount(0)
  await expect(page.getByRole('link', { name: 'Add session' })).toHaveCount(0)
  await expect(roster(page)).toContainText('1 registration: 1 confirmed, 0 waitlisted, 0 cancelled')
  expect(await namesIn(roster(page))).toEqual([PERSON.confirmed])
  for (const name of [PERSON.waitlisted, PERSON.requeued, PERSON.cancelled]) await expect(roster(page)).not.toContainText(name)
  await expect(roster(page).getByRole('button')).toHaveCount(1)
})

test('Refresh registrations re-reads only the roster and shows a participant’s own cancellation', async ({ page, browser }) => {
  await signIn(page)
  const id = await eventId(page, admin.roster_event)
  await page.goto(`/admin/academy/events/${id}`)
  await expect(roster(page)).toContainText('4 registrations: 1 confirmed, 2 waitlisted, 1 cancelled')

  // The waitlisted participant cancels their own registration, through the participant API.
  const context = await browser.newContext({ timezoneId: 'Pacific/Auckland' })
  const participant = await context.newPage()
  await signIn(participant, admin.roster_waitlisted_email)
  const mine = await (await participant.request.get('/api/v1/academy/me/registrations')).json()
  const waiting = [...mine.upcoming, ...mine.past].find(r => r.event_id === id)
  expect(waiting.status).toBe('waitlisted')
  const cancelled = await participant.request.post(`/api/v1/academy/me/registrations/${waiting.id}/cancel`, { headers: ORIGIN, data: {} })
  expect(cancelled.status()).toBe(200)
  await context.close()

  const requests = countRequests(page, (method, path) => path.startsWith('/api/'))
  await roster(page).getByRole('button', { name: 'Refresh registrations' }).click()
  await expect(roster(page)).toContainText('4 registrations: 1 confirmed, 1 waitlisted, 2 cancelled')
  await page.waitForTimeout(500)
  expect(requests.paths).toEqual([`${API}/events/${id}/registrations`])
  expect(await namesIn(group(page, WAITLIST))).toEqual([PERSON.requeued])
  expect(await namesIn(group(page, 'Cancelled'))).toEqual([PERSON.cancelled, PERSON.waitlisted])
})
