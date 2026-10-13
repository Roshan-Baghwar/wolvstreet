import { expect, test } from '@playwright/test'
import admin from './admin.json' with { type: 'json' }
import identity from './identity.json' with { type: 'json' }

// Issue #106: the Access screen (sign-in and WOLVSTREET ID creation on the
// ink plane) and a WOLVSTREET ID created with no event (FQ-20 reversed), in a
// real browser against the real API. Verification email goes through the
// backend's worker to the local SMTP catcher in e2e/backend.py.

const MAILBOX = 'http://127.0.0.1:8025/'
const CANDIDATE = 'e2e-only-candidate-password-river'
const KEY = 'wolvstreet.intent'
const INK = 'rgb(12, 12, 14)'
const FOCUS_ON_INK = 'rgb(154, 162, 255)'
let sequence = 0
const newAddress = tag => `e2e.access.${tag}.${Date.now()}.${(sequence += 1)}@example.com`
const account = n => identity.email.replace('{n}', String(n))
const REGISTRATIONS = '/api/v1/academy/me/registrations'
const EMPTY_EVENTS = 'You have no upcoming Academy events.'
const UNAUTHENTICATED = { detail: { code: 'authentication_required', message: 'Sign in to continue.' } }

async function verificationLink(request, address) {
  let link = null
  await expect.poll(async () => {
    const messages = await (await request.get(MAILBOX)).json()
    const body = messages.findLast(message => message.to === address)?.body ?? ''
    link = body.match(/http:\/\/localhost:5174(\/auth\/verify#token=[A-Za-z0-9_-]+)/)?.[1] ?? null
    return link
  }, { timeout: 15_000 }).not.toBeNull()
  return link
}

test('a WOLVSTREET ID with no event: public Access → create → verify → sign in → the home, with nothing registered', async ({ page, request }) => {
  await page.goto('/access')
  await page.getByRole('link', { name: 'Create WOLVSTREET ID' }).click()
  await expect(page).toHaveURL('/auth/register')
  await expect(page.getByRole('heading', { level: 1, name: 'Create your WOLVSTREET ID' })).toBeVisible()
  await expect(page.getByRole('complementary', { name: 'What you are doing' })).toHaveCount(0)

  const address = newAddress('standalone')
  await page.getByLabel('Full name').fill('Access Newcomer')
  await page.getByLabel('Email', { exact: true }).fill(address)
  await page.getByLabel('Password', { exact: true }).fill(CANDIDATE)
  await page.getByLabel(/Terms of Service, version/).check()
  await page.getByLabel(/Privacy Policy, version/).check()
  await page.getByRole('button', { name: 'Create WOLVSTREET ID' }).click()
  await expect(page).toHaveURL('/auth/check-email')
  await expect(page.getByText(/brought back to this event/)).toHaveCount(0) // no event to return to
  expect(await page.evaluate(key => localStorage.getItem(key), KEY)).toBeNull()

  await page.goto(await verificationLink(request, address))
  await page.getByLabel('Password', { exact: true }).fill(CANDIDATE)
  await page.getByRole('button', { name: 'Verify email address' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Email address verified' })).toBeVisible()

  await page.getByRole('link', { name: 'Sign in' }).last().click()
  await expect(page).toHaveURL('/auth/sign-in')
  await page.getByLabel('Email', { exact: true }).fill(address)
  await page.getByLabel('Password', { exact: true }).fill(CANDIDATE)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page).toHaveURL('/account')
  await expect(page.locator('.ws-site')).not.toHaveClass(/ws-on-ink/) // the home stays on bone
  const mine = await page.request.get('/api/v1/academy/me/registrations')
  expect(await mine.json()).toEqual({ upcoming: [], past: [], cancelled: [] })

  // Your WOLVSTREET (Issue #130, D-1): the same page for a new ID as for any
  // other, with the four environments as peers and no Academy-first default.
  await expect(page).toHaveTitle(/^Your WOLVSTREET/)
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Your WOLVSTREET')
  const explore = page.getByRole('region', { name: 'Explore WOLVSTREET' })
  await expect(explore.getByRole('heading', { level: 3 })).toHaveText(['Academy', 'Lab', 'Floor', 'Mind'])
  const links = explore.getByRole('link')
  await expect(links).toHaveText(['Explore Academy →', 'Explore Lab →', 'Explore Floor →', 'Explore Mind →'])
  expect(await links.evaluateAll(all => all.map(a => a.getAttribute('href')))).toEqual(['/academy', '/lab', '/floor', '/mind'])
  expect((await explore.getByRole('list').innerText()).replace('Open education', '')).not.toMatch(/\bOpen\b|In development|Planned|Internal|Coming soon|Status/)
  await expect(page.getByText('Browse Academy events')).toHaveCount(0)
  const account = page.getByRole('region', { name: 'Account' })
  await expect(account).toContainText('Access Newcomer')
  await expect(account).toContainText(address)
  await expect(page.getByRole('link', { name: 'Academy admin' })).toHaveCount(0)

  // Your Academy events (Issue #132, D-2): no participant record is an empty
  // list, not an error, and offers the existing Explore Academy link only.
  const events = page.getByRole('region', { name: 'Your Academy events' })
  await expect(events).toContainText(EMPTY_EVENTS)
  await expect(events.getByRole('link')).toHaveText(['Explore Academy →'])
  await expect(events.getByRole('link')).toHaveAttribute('href', '/academy')
  await expect(page.getByText(/Continue/)).toHaveCount(0)

  // The keyboard reaches the environments in order from the start of the page's content.
  await page.locator('#main').focus()
  for (const name of ['Explore Academy', 'Explore Lab', 'Explore Floor', 'Explore Mind']) {
    await page.keyboard.press('Tab')
    await expect(explore.getByRole('link', { name })).toBeFocused()
  }

  // Narrow screens: one column, in DOM order, with no horizontal scroll.
  for (const width of [375, 320]) {
    await page.setViewportSize({ width, height: 800 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), `${width}px`).toBe(true)
    const tops = await Promise.all(['.ws-auth-head + .ws-auth-line', '#explore-title', '#academy-events-title', '#account-title'].map(sel => page.locator(sel).evaluate(el => el.getBoundingClientRect().top)))
    expect(tops, `${width}px: orientation → Explore → Your Academy events → Account`).toEqual([...tops].sort((a, b) => a - b))
  }

  await explore.getByRole('link', { name: 'Explore Lab' }).click()
  await expect(page).toHaveURL('/lab') // the public page (same origin here; VITE_SITE_ORIGIN in a two-host build)
})

// Your Academy events (Issue #132, D-2). Real registrations through the
// destination where they can be made; interception stands in only for groups
// impractical to cause here (past, cancelled, an unscheduled event) and for
// failures.

async function signInToAccount(page, n) {
  await page.goto('/auth/sign-in')
  await page.getByLabel('Email', { exact: true }).fill(account(n))
  await page.getByLabel('Password', { exact: true }).fill(identity.password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page).toHaveURL('/account')
}

async function registerAt(page, slug, button) {
  await page.goto(`/my-academy/register/${slug}`)
  await page.getByLabel(/I have read and acknowledge/).check()
  await page.getByRole('button', { name: button }).click()
  await expect(page.getByRole('heading', { level: 1, name: /You’re (registered|on the waitlist)/ })).toBeFocused()
}

function eventSummary(n, title, { starts_at = '2031-03-04T09:00:00', ends_at = '2031-03-04T11:00:00', status = 'published' } = {}) {
  return {
    id: `00000000-0000-4000-8000-00000000000${n}`, slug: `fixture-${n}`, title, summary: null, event_type: 'open_session', status,
    delivery_mode: 'online', timezone: 'UTC', starts_at, ends_at, registration_opens_at: null, registration_closes_at: null,
    registration_open: false, capacity_state: 'unlimited', participation_policy: null, published_at: '2030-01-01T00:00:00',
    cancelled_at: null, cancellation_reason: null, completed_at: null,
  }
}

function registrationOf(n, status, event) {
  return {
    id: `00000000-0000-4000-9000-00000000000${n}`, event_id: event.id, status, source: 'self_service',
    registered_at: '2030-01-02T00:00:00', confirmed_at: null, waitlisted_at: null, cancelled_at: null, cancelled_by: null,
    acknowledgement: null, event,
  }
}

test('Your Academy events lists the server’s upcoming registrations, in its order, and leaves a held intent alone', async ({ page }) => {
  await signInToAccount(page, 20)
  await expect(page.getByRole('region', { name: 'Your Academy events' })).toContainText(EMPTY_EVENTS)
  await registerAt(page, 'e2e-open-session', 'Confirm registration')
  await registerAt(page, 'e2e-waitlist', 'Join waitlist')

  // A valid held intent (D-18) for an event this person could still confirm,
  // as someone who left the destination early would have: the home neither
  // offers to continue nor reads, consumes or clears it. The event is a
  // separate seeded one (published, covered, online, unlimited; no spec
  // registers anyone for it), and the live API proves both premises here.
  const { slug: heldSlug } = admin.roster_empty_event
  const heldEvent = await (await page.request.get(`/api/v1/academy/events/${heldSlug}`)).json()
  expect(heldEvent).toMatchObject({ status: 'published', registration_open: true })
  expect(['unlimited', 'available', 'waitlist']).toContain(heldEvent.capacity_state)
  const before = await (await page.request.get(REGISTRATIONS)).json()
  expect(Object.values(before).flat().map(r => r.event_id)).not.toContain(heldEvent.id)
  const held = await page.evaluate(([key, slug]) => {
    const value = JSON.stringify({ v: 1, kind: 'academy.event.register', params: { slug }, created_at: Date.now() })
    localStorage.setItem(key, value)
    return value
  }, [KEY, heldSlug])
  await page.goto('/account')
  const events = page.getByRole('region', { name: 'Your Academy events' })
  const { upcoming } = await (await page.request.get(REGISTRATIONS)).json()
  expect(upcoming.map(r => r.status).sort()).toEqual(['confirmed', 'waitlisted'])
  const items = events.getByRole('listitem')
  await expect(items).toHaveCount(2)
  const labels = { confirmed: 'Registered', waitlisted: 'On the waitlist' }
  for (const [index, registration] of upcoming.entries()) {
    const item = items.nth(index)
    await expect(item.getByRole('link')).toHaveText(registration.event.title)
    await expect(item.getByRole('link')).toHaveAttribute('href', `/academy/events/${registration.event.slug}`)
    await expect(item.locator('.ws-info')).toHaveText(labels[registration.status])
    await expect(item.locator('time')).toBeVisible()
  }
  await expect(events).not.toContainText(EMPTY_EVENTS)
  await expect(page.getByText(/Continue/)).toHaveCount(0)
  expect(await page.evaluate(key => localStorage.getItem(key), KEY)).toBe(held)

  await items.first().getByRole('link').click()
  await expect(page).toHaveURL(`/academy/events/${upcoming[0].event.slug}`) // the public page, not the registration flow
})

test('Your Academy events shows only the upcoming group, and an unscheduled event without a date', async ({ page }) => {
  await signInToAccount(page, 23)
  const body = {
    upcoming: [
      registrationOf(1, 'confirmed', eventSummary(1, 'Scheduled Session')),
      registrationOf(2, 'waitlisted', eventSummary(2, 'Unscheduled Workshop', { starts_at: null, ends_at: null })),
    ],
    past: [registrationOf(3, 'confirmed', eventSummary(3, 'Past Session', { starts_at: '2020-01-01T09:00:00', ends_at: '2020-01-01T11:00:00', status: 'completed' }))],
    cancelled: [
      registrationOf(4, 'cancelled', eventSummary(4, 'Dropped Session')),
      registrationOf(5, 'confirmed', eventSummary(5, 'Called Off Session', { status: 'cancelled' })),
    ],
  }
  await page.route(`**${REGISTRATIONS}`, route => route.fulfill({ json: body }))
  await page.reload()
  const items = page.getByRole('region', { name: 'Your Academy events' }).getByRole('listitem')
  await expect(items).toHaveCount(2)
  await expect(items.getByRole('link')).toHaveText(['Scheduled Session', 'Unscheduled Workshop'])
  await expect(items.nth(0).locator('.ws-info')).toHaveText('Registered')
  await expect(items.nth(0).locator('time')).toHaveAttribute('datetime', '2031-03-04T09:00:00.000Z')
  await expect(items.nth(1).locator('.ws-info')).toHaveText('On the waitlist')
  await expect(items.nth(1)).toContainText('Schedule to be announced')
  await expect(items.nth(1).locator('time')).toHaveCount(0)
  for (const title of ['Past Session', 'Dropped Session', 'Called Off Session']) await expect(page.getByText(title)).toHaveCount(0)
})

test('Your Academy events: a failure offers a retry and never the empty list; a 401 asks the session again', async ({ page }) => {
  await signInToAccount(page, 23)
  const details = page.getByRole('region', { name: 'Account' })
  const events = page.getByRole('region', { name: 'Your Academy events' })

  // A retryable failure: the section says so, the account details stay, and Try again recovers.
  await page.route(`**${REGISTRATIONS}`, route => route.fulfill({ status: 500, json: { detail: 'down' } }))
  await page.reload()
  await expect(events).toContainText('Your Academy events could not be loaded.')
  await expect(events).not.toContainText(EMPTY_EVENTS)
  await expect(details).toContainText(account(23))
  await page.unroute(`**${REGISTRATIONS}`)
  await events.getByRole('button', { name: 'Try again' }).click()
  await expect(events).toContainText(EMPTY_EVENTS)

  // A 401 while /auth/me still answers: the session is asked again, stays
  // signed in, and the section offers a retry, not "no events".
  await page.route(`**${REGISTRATIONS}`, route => route.fulfill({ status: 401, json: UNAUTHENTICATED }))
  await page.reload()
  await expect(events).toContainText('Your Academy events could not be loaded.')
  const asked = page.waitForRequest(req => new URL(req.url()).pathname === '/api/v1/auth/me')
  await events.getByRole('button', { name: 'Try again' }).click()
  await asked
  await expect(events).toContainText('Your Academy events could not be loaded.')
  await expect(page).toHaveURL('/account')
  await expect(events).not.toContainText(EMPTY_EVENTS)

  // A session that has really ended: the protected route takes over.
  await page.route('**/api/v1/auth/me', route => route.fulfill({ status: 401, json: UNAUTHENTICATED }))
  await events.getByRole('button', { name: 'Try again' }).click()
  await expect(page).toHaveURL('/auth/sign-in')
  await expect(page.getByText(EMPTY_EVENTS)).toHaveCount(0)
})

test('the Access screen: one ink plane, a two-way switch, and the four environments with no rollout state', async ({ page }) => {
  for (const [path, current, other] of [['/auth/sign-in', 'Sign in', 'Create WOLVSTREET ID'], ['/auth/register', 'Create WOLVSTREET ID', 'Sign in']]) {
    await page.goto(path)
    expect(await page.locator('.ws-site').evaluate(el => getComputedStyle(el).backgroundColor)).toBe(INK)
    const access = page.getByRole('navigation', { name: 'WOLVSTREET Access' })
    await expect(access.getByRole('link', { name: current })).toHaveAttribute('aria-current', 'page')
    await expect(access.getByRole('link', { name: other })).not.toHaveAttribute('aria-current', 'page')
    const ledger = page.getByRole('region', { name: 'Where your ID works' })
    await expect(ledger.getByRole('listitem')).toHaveText([
      'AcademyOpen education in how markets, risk and decisions actually work.',
      'LabStructured, measured development of professional capability.',
      'FloorA professional environment for serious, sustained practice.',
      'MindHuman performance and well-being, across every stage.',
    ])
    // Introduced, never ranked by rollout: no status or availability label.
    expect((await ledger.innerText()).replace('Open education', '')).not.toMatch(/\bOpen\b|explorable|In development|Planned|Coming soon|Unavailable|Not yet|Status/i)
    await expect(page.locator('header .ws-app-signin')).toHaveCount(0) // the screen is sign-in
  }
  // The way back to the public site (same origin here; VITE_SITE_ORIGIN in a two-host build).
  await page.getByRole('link', { name: 'Back to WOLVSTREET' }).click()
  await expect(page).toHaveURL('/')
  await expect(page.locator('header.ws-header')).toBeVisible()

  // Every other application page stays on bone, and offers the general Sign in.
  await page.goto('/auth/check-email')
  expect(await page.locator('.ws-site').evaluate(el => getComputedStyle(el).backgroundColor)).not.toBe(INK)
  await expect(page.locator('header').getByRole('link', { name: 'Sign in' })).toHaveAttribute('href', '/auth/sign-in')
})

test('the Access screen works with the keyboard alone, shows the ink focus ring, and fits 320px', async ({ page }) => {
  await page.goto('/auth/sign-in')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: 'Skip to content' })).toBeFocused()
  await page.keyboard.press('Tab') // the mark
  await page.keyboard.press('Tab') // Back to WOLVSTREET
  await page.keyboard.press('Tab')
  const signIn = page.getByRole('navigation', { name: 'WOLVSTREET Access' }).getByRole('link', { name: 'Sign in' })
  await expect(signIn).toBeFocused()
  expect(await signIn.evaluate(el => getComputedStyle(el).outlineColor)).toBe(FOCUS_ON_INK)
  await page.keyboard.press('Tab')
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL('/auth/register')
  await expect(page.getByRole('heading', { level: 1, name: 'Create your WOLVSTREET ID' })).toBeVisible()

  await page.setViewportSize({ width: 320, height: 800 })
  for (const path of ['/auth/sign-in', '/auth/register']) {
    await page.goto(path)
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    // On a phone the way back reads "Back ↗"; its accessible name stays whole.
    const back = page.getByRole('link', { name: 'Back to WOLVSTREET' })
    await expect(back).toBeVisible()
    expect(await back.locator('.ws-app-back-long').evaluate(el => el.getBoundingClientRect().width)).toBeLessThanOrEqual(1)
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), path).toBe(true)
    // The form comes before the environments on a narrow screen.
    const [form, ledger] = await Promise.all(['.ws-entry-panel', '.ws-entry-ledger'].map(sel => page.locator(sel).evaluate(el => el.getBoundingClientRect().top)))
    expect(form).toBeLessThan(ledger)
  }
})
