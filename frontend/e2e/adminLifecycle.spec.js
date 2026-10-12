import { expect, test } from '@playwright/test'
import academy from './academy.json' with { type: 'json' }
import admin from './admin.json' with { type: 'json' }
import identity from './identity.json' with { type: 'json' }

// Issue #106 Milestone B-2b: publish, cancel and complete an Academy event in
// the admin console, against the real API, with the browser in
// Pacific/Auckland (unlike every event zone). The backend runs in the
// approved draft policy mode (e2e/backend.py: ENVIRONMENT=test and the draft
// participation-policy version), which is what lets the cancellation test
// obtain a real, confirmed registration through the participant API.
// Interception only stands in for refusals, lost answers and a failing
// policy or sessions read.

test.use({ timezoneId: 'Pacific/Auckland' })

const API = '/api/v1/academy/admin'
const POLICY = '/api/v1/academy/participation-policy'
const ORIGIN = { Origin: 'http://localhost:5174' }
const ZONE = 'Asia/Kolkata'
let sequence = 0
const uniqueSlug = tag => `e2e-b2b-${tag}-${Date.now().toString(36)}-${(sequence += 1)}`

// 'YYYY-MM-DDTHH:mm' in Asia/Kolkata, `days` from now at the given time.
function kolkata(days, time) {
  const parts = Object.fromEntries(new Intl.DateTimeFormat('en-CA', { timeZone: ZONE, year: 'numeric', month: '2-digit', day: '2-digit' })
    .formatToParts(new Date(Date.now() + days * 86_400_000)).map(part => [part.type, part.value]))
  return `${parts.year}-${parts.month}-${parts.day}T${time}`
}

async function signIn(page, email = admin.lifecycle_admin_email) {
  await page.goto('/auth/sign-in')
  await page.getByLabel('Email', { exact: true }).fill(email)
  await page.getByLabel('Password', { exact: true }).fill(identity.password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page).toHaveURL('/account')
}

// A draft through the admin form; returns { id, slug }.
async function createDraft(page, { title = 'E2E Lifecycle Event', covered = false, closes = null } = {}) {
  const slug = uniqueSlug('event')
  await page.goto('/admin/academy/events/new')
  await page.getByLabel('Title').fill(title)
  await page.getByLabel('Slug').fill(slug)
  await page.getByLabel('Event type').selectOption('workshop')
  await page.getByLabel('Delivery').selectOption('online')
  await page.getByLabel('Timezone').selectOption(ZONE)
  if (covered) await page.getByLabel('Covered by the Academy participation policy').check()
  if (closes) await page.getByLabel('Registration closes').fill(closes)
  await page.getByRole('button', { name: 'Create draft event' }).click()
  await expect(page.getByRole('status')).toHaveText('Event created as a draft.')
  return { id: new URL(page.url()).pathname.split('/').pop(), slug }
}

async function addSession(page, eventId, { title, starts, ends }) {
  await page.goto(`/admin/academy/events/${eventId}/sessions/new`)
  await page.getByLabel('Title').fill(title)
  await page.getByLabel('Starts').fill(starts)
  await page.getByLabel('Ends').fill(ends)
  await page.getByRole('button', { name: 'Add session' }).click()
  await expect(page.getByRole('status')).toHaveText('Session added.')
}

const actions = page => page.locator('.ws-admin-lifecycle')
const sessionItem = (page, name) => page.locator('.ws-admin-session').filter({ has: page.getByRole('heading', { level: 3, name }) })

async function publish(page) {
  await actions(page).getByRole('button', { name: 'Publish event' }).click()
  await expect(page.getByRole('heading', { level: 3, name: 'Publish this event?' })).toBeFocused()
  await actions(page).getByRole('button', { name: 'Publish event' }).click()
  await expect(page.getByRole('status')).toHaveText('Event published.')
}

function countRequests(page, method, fragment) {
  const counter = { count: 0 }
  page.on('request', request => {
    if (request.method() === method && new URL(request.url()).pathname.includes(fragment)) counter.count += 1
  })
  return counter
}

async function adminRead(page, path) {
  const answer = await page.request.get(`${API}${path}`)
  expect(answer.status()).toBe(200)
  return answer.json()
}

test('create → session → publish: the public page shows the session at the entered time in the event zone', async ({ page }) => {
  expect(await page.evaluate(() => Intl.DateTimeFormat().resolvedOptions().timeZone)).toBe('Pacific/Auckland')
  await signIn(page)
  const { id, slug } = await createDraft(page, { title: 'E2E Published Journey' })
  await expect(actions(page).getByRole('button', { name: 'Publish event' })).toBeDisabled()
  await expect(actions(page)).toContainText('Add at least one scheduled session to publish.')
  await expect(page.getByRole('link', { name: 'View the public page' })).toHaveCount(0)

  await addSession(page, id, { title: 'Main session', starts: kolkata(7, '10:00'), ends: kolkata(7, '12:00') })
  await actions(page).getByRole('button', { name: 'Publish event' }).click()
  const panel = page.locator('.ws-admin-confirm')
  await expect(panel).toContainText('The event becomes public at /academy/events/' + slug)
  await expect(panel).toContainText('Covered by the participation policyNo')
  await expect(panel).toContainText('A participation-policy version is publishedYes, at the moment')
  await expect(panel).toContainText('It does not by itself open registration')
  await panel.getByRole('button', { name: 'Publish event' }).click()
  await expect(page.getByRole('status')).toHaveText('Event published.')
  await expect(page.getByRole('heading', { level: 1, name: 'E2E Published Journey' })).toBeFocused()
  await expect(page.locator('.ws-facts')).toContainText('StatusPublished')
  expect((await adminRead(page, `/events/${id}`)).status).toBe('published')

  await page.getByRole('link', { name: 'View the public page' }).click()
  await expect(page).toHaveURL(`/academy/events/${slug}`)
  await expect(page.locator('.ws-event-session').filter({ hasText: 'Main session' })).toContainText('10:00–12:00 GMT+5:30')
  await page.goto('/academy')
  await expect(page.getByText('E2E Published Journey').first()).toBeVisible()

  await page.goto(`/admin/academy/events/${id}/edit`)
  await expect(page.getByLabel('Slug')).toBeDisabled()
  await expect(page.getByLabel('Timezone')).toBeDisabled()
})

test('the policy snapshot never claims registration opens, and a failed policy read sends no second publish', async ({ page }) => {
  await signIn(page)
  const { id } = await createDraft(page, { title: 'E2E Policy Snapshot', covered: true })
  await addSession(page, id, { title: 'Snapshot session', starts: kolkata(8, '10:00'), ends: kolkata(8, '11:00') })
  const publishes = countRequests(page, 'POST', '/publish')

  await page.route(`**${POLICY}`, route => route.fulfill({ status: 503, json: { detail: { code: 'academy_registration_unavailable', message: 'x' } } }))
  await actions(page).getByRole('button', { name: 'Publish event' }).click()
  const panel = page.locator('.ws-admin-confirm')
  await expect(panel).toContainText('A participation-policy version is publishedNo')
  await expect(panel).toContainText('Covered by the participation policyYes')
  await expect(panel).not.toContainText(/registration (will|is) open/i)
  await panel.getByRole('button', { name: 'Keep as it is' }).click()
  await page.unrouteAll({ behavior: 'wait' })

  await page.route(`**${POLICY}`, route => route.fulfill({ status: 500, body: 'Internal Server Error' }))
  await actions(page).getByRole('button', { name: 'Publish event' }).click()
  await expect(panel).toContainText('A participation-policy version is publishedCouldn’t be checked')
  await expect(panel).not.toContainText(/registration (will|is) open/i)
  await panel.getByRole('button', { name: 'Publish event' }).click()
  await expect(page.getByRole('status')).toHaveText('Event published.')
  await page.waitForTimeout(1000)
  expect(publishes.count).toBe(1)
  await page.unrouteAll({ behavior: 'wait' })
})

test('an event stored with a timezone this browser does not know: warned, not blocked, times unchanged', async ({ page }) => {
  await signIn(page)
  const created = await page.request.post(`${API}/events`, {
    headers: ORIGIN,
    data: { slug: uniqueSlug('mars'), title: 'E2E Unknown Zone Publish', event_type: 'workshop', delivery_mode: 'online', timezone: 'Mars/Base' },
  })
  expect(created.status()).toBe(201)
  const event = await created.json()
  const added = await page.request.post(`${API}/events/${event.id}/sessions`, {
    headers: ORIGIN, data: { starts_at: '2030-01-10T04:30:00Z', ends_at: '2030-01-10T06:30:00Z', delivery_mode: 'online' },
  })
  expect(added.status()).toBe(201)
  const publishes = countRequests(page, 'POST', '/publish')
  await page.goto(`/admin/academy/events/${event.id}`)
  await actions(page).getByRole('button', { name: 'Publish event' }).click()
  await expect(page.locator('.ws-admin-confirm')).toContainText('Its timezone, Mars/Base, isn’t one this browser knows: the public page will show its times in UTC.')
  await page.locator('.ws-admin-confirm').getByRole('button', { name: 'Publish event' }).click()
  await expect(page.getByRole('status')).toHaveText('Event published.')
  expect(publishes.count).toBe(1)
  const [stored] = await adminRead(page, `/events/${event.id}/sessions`)
  expect([stored.starts_at, stored.ends_at]).toEqual(['2030-01-10T04:30:00', '2030-01-10T06:30:00'])
})

test('a failed sessions read is not zero sessions: nothing is offered until the read succeeds', async ({ page }) => {
  await signIn(page)
  const { id } = await createDraft(page, { title: 'E2E Sessions Read' })
  await addSession(page, id, { title: 'Read session', starts: kolkata(9, '10:00'), ends: kolkata(9, '11:00') })
  const lifecycle = countRequests(page, 'POST', `/events/${id}/`)
  await page.route(`**${API}/events/${id}/sessions`, route => (route.request().method() === 'GET'
    ? route.fulfill({ status: 500, body: 'Internal Server Error' })
    : route.fallback()))
  await page.goto(`/admin/academy/events/${id}`)
  await expect(actions(page)).toContainText('The sessions couldn’t be loaded, so this event’s actions aren’t available.')
  await expect(actions(page).getByRole('button', { name: 'Publish event' })).toHaveCount(0)
  await expect(actions(page)).not.toContainText('Add at least one scheduled session')
  await page.unrouteAll({ behavior: 'wait' })
  await actions(page).getByRole('button', { name: 'Try again' }).click()
  await expect(actions(page).getByRole('button', { name: 'Publish event' })).toBeEnabled()
  expect(lifecycle.count).toBe(0)
})

test('cancelling keeps a real confirmed registration, cancels only scheduled sessions, and shows the reason publicly', async ({ page, browser }) => {
  await signIn(page)
  // Registration opens at publication; it closes explicitly in two weeks,
  // so the session that has already taken place cannot close it.
  const { id, slug } = await createDraft(page, { title: 'E2E Cancel With Registration', covered: true, closes: kolkata(14, '18:00') })
  await addSession(page, id, { title: 'Yesterday', starts: kolkata(-1, '10:00'), ends: kolkata(-1, '11:00') })
  await sessionItem(page, 'Yesterday').getByRole('button', { name: 'Mark Yesterday completed' }).click()
  await expect(page.locator('.ws-admin-confirm')).not.toContainText('scheduled to end')
  await page.getByRole('button', { name: 'Mark completed', exact: true }).click()
  await expect(page.getByRole('status')).toHaveText('Session marked completed.')
  await addSession(page, id, { title: 'Next week', starts: kolkata(7, '10:00'), ends: kolkata(7, '12:00') })
  await publish(page)

  // The participant registers through the real participant API.
  const participantContext = await browser.newContext({ timezoneId: 'Pacific/Auckland' })
  const participant = await participantContext.newPage()
  await signIn(participant, admin.lifecycle_participant_email)
  const policy = await (await participant.request.get(POLICY)).json()
  expect(policy.version).toBe(academy.policy_version)
  const registered = await participant.request.post('/api/v1/academy/me/registrations', {
    headers: ORIGIN, data: { event_id: id, participation_policy_version: policy.version },
  })
  expect(registered.status()).toBe(201)
  const registration = await registered.json()
  expect(registration.status).toBe('confirmed')
  await participantContext.close()
  const [before] = await adminRead(page, `/events/${id}/registrations`)
  expect(before.acknowledgement.policy_version).toBe(academy.policy_version)

  await page.goto(`/admin/academy/events/${id}`)
  await actions(page).getByRole('button', { name: 'Cancel event' }).click()
  const panel = page.locator('.ws-admin-confirm')
  await expect(panel).toContainText('Its 1 scheduled session is cancelled with the same reason. Completed sessions keep their status.')
  await expect(panel).toContainText('The reason is shown publicly on the event page.')
  await expect(panel).toContainText('Registrations are not changed, and participants are not notified automatically.')
  await panel.getByRole('button', { name: 'Cancel event' }).click()
  await expect(panel.getByLabel('Reason')).toHaveAttribute('aria-invalid', 'true')
  await panel.getByLabel('Reason').fill('E2E venue unavailable')
  await panel.getByRole('button', { name: 'Cancel event' }).click()
  await expect(page.getByRole('status')).toHaveText('Event cancelled. Its scheduled sessions were cancelled; registrations are unchanged.')
  await expect(actions(page)).toContainText('This event is cancelled and read-only.')
  await expect(page.getByRole('link', { name: 'Edit event' })).toHaveCount(0)
  await expect(page.getByRole('link', { name: 'Add session' })).toHaveCount(0)
  // The roster (B-3) shows the preserved registration as confirmed.
  const confirmed = page.locator('.ws-admin-roster-group').filter({ has: page.getByRole('heading', { level: 3, name: 'Confirmed', exact: true }) })
  await expect(confirmed).toContainText(admin.lifecycle_participant_email)

  const [after] = await adminRead(page, `/events/${id}/registrations`)
  expect([after.id, after.status, after.acknowledgement]).toEqual([registration.id, 'confirmed', before.acknowledgement])
  const sessions = Object.fromEntries((await adminRead(page, `/events/${id}/sessions`)).map(s => [s.title, s]))
  expect([sessions['Next week'].status, sessions['Next week'].cancellation_reason]).toEqual(['cancelled', 'E2E venue unavailable'])
  expect(sessions.Yesterday.status).toBe('completed')

  await page.goto(`/academy/events/${slug}`)
  await expect(page.getByText('E2E venue unavailable').first()).toBeVisible()
  await expect(page.locator('.ws-event-session').filter({ hasText: 'Next week' })).toContainText('E2E venue unavailable')
  await expect(page.getByText('Cancelled').first()).toBeVisible()
})

// F-3 (Issue #106): "Keep as it is" closes a confirmation without acting and
// returns keyboard focus to the button that opened it, for every event and
// session panel. Confirming is not a dismissal: focus still goes where the
// completed action sends it. Driven with the keyboard only.
test('dismissing a confirmation returns focus to its trigger; confirming keeps its own focus (F-3)', async ({ page }) => {
  await signIn(page)
  const { id } = await createDraft(page, { title: 'E2E Focus Return' })
  await addSession(page, id, { title: 'Focus session', starts: kolkata(9, '10:00'), ends: kolkata(9, '11:00') })
  await page.goto(`/admin/academy/events/${id}`)
  const session = () => sessionItem(page, 'Focus session')

  async function openAndKeep(trigger, panel, title) {
    await trigger().focus()
    await page.keyboard.press('Enter')
    await expect(panel().getByRole('heading', { name: title })).toBeFocused()
    await panel().getByRole('button', { name: 'Keep as it is' }).focus()
    await page.keyboard.press('Enter')
    await expect(page.locator('.ws-admin-confirm')).toHaveCount(0)
    await expect(trigger()).toBeFocused()
  }

  const lifecycleButton = name => () => actions(page).getByRole('button', { name, exact: true })
  await openAndKeep(lifecycleButton('Publish event'), () => actions(page), 'Publish this event?')

  // Confirming publishes: focus goes to the event heading with its notice, as before.
  await lifecycleButton('Publish event')().focus()
  await page.keyboard.press('Enter')
  await actions(page).getByRole('button', { name: 'Publish event' }).focus()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('status').first()).toHaveText('Event published.')
  await expect(page.getByRole('heading', { level: 1 })).toBeFocused()

  await openAndKeep(lifecycleButton('Cancel event'), () => actions(page), 'Cancel this event?')
  await openAndKeep(() => session().getByRole('button', { name: 'Mark Focus session completed' }), session, 'Mark Focus session completed?')
  await openAndKeep(() => session().getByRole('button', { name: 'Cancel Focus session' }), session, 'Cancel Focus session?')

  // Confirming a session action: focus goes to the Sessions heading, as before.
  await session().getByRole('button', { name: 'Mark Focus session completed' }).focus()
  await page.keyboard.press('Enter')
  await session().getByRole('button', { name: 'Mark completed', exact: true }).focus()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { level: 2, name: 'Sessions' })).toBeFocused()

  await openAndKeep(lifecycleButton('Mark event completed'), () => actions(page), 'Mark this event completed?')
})

test('complete: unavailable while a session is scheduled, then the event is completed and read-only', async ({ page }) => {
  await signIn(page)
  const { id, slug } = await createDraft(page, { title: 'E2E Complete' })
  await addSession(page, id, { title: 'Only session', starts: kolkata(6, '10:00'), ends: kolkata(6, '11:00') })
  await publish(page)
  await expect(actions(page).getByRole('button', { name: 'Mark event completed' })).toBeDisabled()
  await expect(actions(page)).toContainText('Complete or cancel its scheduled sessions first.')
  await sessionItem(page, 'Only session').getByRole('button', { name: 'Mark Only session completed' }).click()
  await page.getByRole('button', { name: 'Mark completed', exact: true }).click()
  await expect(page.getByRole('status')).toHaveText('Session marked completed.')
  await actions(page).getByRole('button', { name: 'Mark event completed' }).click()
  await expect(page.locator('.ws-admin-confirm')).toContainText('The public page will show the event as having taken place.')
  await page.locator('.ws-admin-confirm').getByRole('button', { name: 'Mark event completed' }).click()
  await expect(page.getByRole('status')).toHaveText('Event marked completed.')
  await expect(actions(page)).toContainText('This event is completed and read-only.')
  await expect(page.getByRole('link', { name: /^Edit/ })).toHaveCount(0)
  await expect(page.getByRole('link', { name: 'Add session' })).toHaveCount(0)
  await expect(page.locator('.ws-admin-lifecycle button')).toHaveCount(0)
  await page.goto(`/academy/events/${slug}`)
  await expect(page.getByText('Event has taken place').first()).toBeVisible()
})

test('lifecycle refusals and lost answers: stated, sent once, the reason kept, a reload offered', async ({ page }) => {
  await signIn(page)
  const { id } = await createDraft(page, { title: 'E2E Lifecycle Refusals' })
  await addSession(page, id, { title: 'Refusal session', starts: kolkata(5, '10:00'), ends: kolkata(5, '11:00') })
  const posts = countRequests(page, 'POST', `/events/${id}/`)
  const panel = page.locator('.ws-admin-confirm')

  await page.route(`**${API}/events/${id}/publish`, route => route.fulfill({ status: 409, json: { detail: { code: 'academy_event_not_publishable', message: 'x' } } }))
  await actions(page).getByRole('button', { name: 'Publish event' }).click()
  await panel.getByRole('button', { name: 'Publish event' }).click()
  await expect(page.locator('.ws-form-error')).toContainText('This event has no scheduled session any more, so it can’t be published. Nothing was changed.')
  await expect(panel.getByRole('button', { name: 'Reload the event' })).toBeVisible()
  expect(posts.count).toBe(1)
  await page.unrouteAll({ behavior: 'wait' })

  await page.route(`**${API}/events/${id}/publish`, route => route.abort('connectionreset'))
  await panel.getByRole('button', { name: 'Publish event' }).click()
  await expect(page.locator('.ws-form-error')).toContainText('The outcome is unknown: the event may or may not have been published. Reload to check.')
  await page.waitForTimeout(1000)
  expect(posts.count).toBe(2)
  await page.unrouteAll({ behavior: 'wait' })
  await panel.getByRole('button', { name: 'Reload the event' }).click()
  await expect(page.locator('.ws-facts')).toContainText('StatusDraft')

  await publish(page)
  posts.count = 0
  await page.route(`**${API}/events/${id}/complete`, route => route.fulfill({ status: 409, json: { detail: { code: 'academy_invalid_event_transition', message: 'x' } } }))
  await sessionItem(page, 'Refusal session').getByRole('button', { name: 'Cancel Refusal session' }).click()
  await page.getByLabel('Reason').fill('Moved online')
  await page.getByRole('button', { name: 'Cancel session' }).click()
  await expect(page.getByRole('status')).toHaveText('Session cancelled. The event is unchanged.')
  await actions(page).getByRole('button', { name: 'Mark event completed' }).click()
  await panel.getByRole('button', { name: 'Mark event completed' }).click()
  await expect(page.locator('.ws-form-error')).toContainText('This event’s state has changed since the page loaded. Nothing was changed.')
  expect(posts.count).toBe(1)
  await panel.getByRole('button', { name: 'Keep as it is' }).click()
  await page.unrouteAll({ behavior: 'wait' })

  await page.route(`**${API}/events/${id}/cancel`, route => route.fulfill({ status: 422, json: { detail: { code: 'academy_invalid_cancellation', message: 'x' } } }))
  await actions(page).getByRole('button', { name: 'Cancel event' }).click()
  await panel.getByLabel('Reason').fill('Kept after a refusal')
  await panel.getByRole('button', { name: 'Cancel event' }).click()
  await expect(panel.getByLabel('Reason')).toHaveAttribute('aria-invalid', 'true')
  await expect(panel.getByLabel('Reason')).toHaveValue('Kept after a refusal')
  expect(posts.count).toBe(2)
  await page.unrouteAll({ behavior: 'wait' })

  await page.route(`**${API}/events/${id}/cancel`, route => route.fulfill({ status: 502, body: 'Bad Gateway' }))
  await panel.getByRole('button', { name: 'Cancel event' }).click()
  await expect(page.locator('.ws-form-error')).toContainText('The outcome is unknown: the event may or may not have been cancelled. Reload to check.')
  await page.waitForTimeout(1000)
  expect(posts.count).toBe(3)
  await page.unrouteAll({ behavior: 'wait' })
  expect((await adminRead(page, `/events/${id}`)).status).toBe('published')
})
