import { expect, test } from '@playwright/test'
import academy from './academy.json' with { type: 'json' }
import admin from './admin.json' with { type: 'json' }
import identity from './identity.json' with { type: 'json' }

// Issue #106 Slice D-b: Academy event registration end to end, in a real
// browser against the real API, in the Academy spec's draft mode (§9.9.3:
// ENVIRONMENT=test, a throwaway database, the draft policy identifier; see
// e2e/backend.py). Interception only stands in for answers that are
// impractical to cause for real (a policy version changing between showing
// and submitting, an unknown version, an ended session); every registration
// that succeeds is the backend's own.

const KEY = 'wolvstreet.intent'
const MAILBOX = 'http://127.0.0.1:8025/'
const CANDIDATE = 'e2e-only-candidate-password-river'
const DRAFT = academy.policy_version
const REGISTRATIONS = '/api/v1/academy/me/registrations'
const account = n => identity.email.replace('{n}', String(n))
let sequence = 0
const newAddress = tag => `e2e.academy.${tag}.${Date.now()}.${(sequence += 1)}@example.com`
const stored = page => page.evaluate(key => localStorage.getItem(key), KEY)
const destination = slug => `/my-academy/register/${slug}`
const entry = slug => `${destination(slug)}?intent=academy.event.register&slug=${slug}`

async function signIn(page, email, password = identity.password) {
  await page.getByLabel('Email', { exact: true }).fill(email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
}

// The page's own view of the caller's registrations, with its session cookie.
async function mine(page) {
  const answer = await page.request.get(REGISTRATIONS)
  expect(answer.status()).toBe(200)
  return answer.json()
}

function countPosts(page) {
  const counter = { posts: 0 }
  page.on('request', req => { if (req.method() === 'POST' && new URL(req.url()).pathname === REGISTRATIONS) counter.posts += 1 })
  return counter
}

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

async function createAccount(page, address) {
  await page.getByLabel('Full name').fill('Academy Newcomer')
  await page.getByLabel('Email', { exact: true }).fill(address)
  await page.getByLabel('Password', { exact: true }).fill(CANDIDATE)
  await page.getByLabel(/Terms of Service, version/).check()
  await page.getByLabel(/Privacy Policy, version/).check()
  await page.getByRole('button', { name: 'Create WOLVSTREET ID' }).click()
  await expect(page).toHaveURL('/auth/check-email')
}

async function verify(page, link) {
  await page.goto(link)
  await page.getByLabel('Password', { exact: true }).fill(CANDIDATE)
  await page.getByRole('button', { name: 'Verify email address' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Email address verified' })).toBeVisible()
}

// Signed in as account(n) on the confirmation for `slug`, reached by its entry.
async function atConfirmation(page, n, slug = 'e2e-open-session') {
  await page.goto(entry(slug))
  await expect(page).toHaveURL(destination(slug))
  await page.getByRole('main').getByRole('link', { name: 'Sign in' }).click()
  await signIn(page, account(n))
  await expect(page).toHaveURL(destination(slug))
}

test('public event pages offer Register only while registration is open, as an entry to the destination', async ({ page }) => {
  await page.goto('/academy/events/e2e-open-session')
  const register = page.getByRole('link', { name: 'Register for E2E Open Session' })
  await expect(register).toHaveAttribute('href', entry('e2e-open-session'))
  await page.goto('/academy/events/e2e-waitlist')
  await expect(page.getByRole('link', { name: 'Join waitlist for E2E Waitlist Session' })).toHaveAttribute('href', entry('e2e-waitlist'))
  for (const [slug, state] of [['e2e-full', 'Full'], ['e2e-uncovered', 'Registration not available'], ['e2e-closed', 'Registration closed']]) {
    await page.goto(`/academy/events/${slug}`)
    await expect(page.locator('.ws-event-register-state')).toHaveText(state)
    await expect(page.locator('a[href*="/my-academy/"]')).toHaveCount(0)
  }
})

test('newcomer: event → bridge → create account → verify → sign in → confirm the draft wording → registered, once', async ({ page, context, request }) => {
  const posts = countPosts(page)
  await page.goto('/academy/events/e2e-open-session')
  await page.getByRole('link', { name: 'Register for E2E Open Session' }).click()
  await expect(page).toHaveURL(destination('e2e-open-session')) // the intent parameters left the address bar
  expect(JSON.parse(await stored(page))).toMatchObject({ kind: 'academy.event.register', params: { slug: 'e2e-open-session' } })
  await expect(page.getByRole('heading', { level: 1, name: 'Continue with WOLVSTREET' })).toBeVisible()
  await expect(page.getByRole('complementary', { name: 'What you are doing' })).toContainText('E2E Open Session')

  await page.getByRole('main').getByRole('link', { name: 'Create WOLVSTREET ID' }).click()
  await expect(page).toHaveURL('/auth/register')
  await expect(page.getByRole('complementary', { name: 'What you are doing' })).toContainText('E2E Open Session')
  const address = newAddress('newcomer')
  await createAccount(page, address)
  await expect(page.getByRole('complementary', { name: 'What you are doing' })).toContainText('E2E Open Session')
  await expect(page.getByText(/sign in in this browser and you will be brought back to this event/)).toBeVisible()

  const tab = await context.newPage()
  await verify(tab, await verificationLink(request, address))
  await expect(tab.getByText(/Verifying does not sign you in or register you for an event\./)).toBeVisible()
  await tab.goto('/auth/sign-in')
  await signIn(tab, address, CANDIDATE)
  await expect(tab).toHaveURL(destination('e2e-open-session'))

  // I-5: nothing registered by account creation, verification, sign-in or resuming.
  expect(await mine(tab)).toEqual({ upcoming: [], past: [], cancelled: [] })
  await expect(tab.getByRole('heading', { level: 1, name: 'Confirm your registration' })).toBeVisible()
  await expect(tab.getByRole('note')).toHaveText(/^Unreviewed development draft — not approved policy\./)
  await expect(tab.getByRole('heading', { level: 2, name: 'Before you register' })).toBeVisible()
  const box = tab.getByLabel('I have read and acknowledge the participation expectations and risk information above.')
  const confirm = tab.getByRole('button', { name: 'Confirm registration' })
  await expect(box).not.toBeChecked()
  await expect(confirm).toBeDisabled()
  await expect(tab.getByText('Tick the box to confirm you have read the information above.')).toBeVisible()
  expect(await stored(tab)).toBeNull() // I-3: consumed once the confirmation rendered
  expect(posts.posts).toBe(0)

  const sent = tab.waitForRequest(req => req.method() === 'POST' && new URL(req.url()).pathname === REGISTRATIONS)
  await box.check()
  await confirm.click()
  expect((await sent).postDataJSON()).toEqual({ event_id: expect.any(String), participation_policy_version: DRAFT })
  await expect(tab.getByRole('heading', { level: 1, name: 'You’re registered' })).toBeFocused()
  const after = await mine(tab)
  expect(after.upcoming).toHaveLength(1)
  expect(after.upcoming[0]).toMatchObject({ status: 'confirmed', acknowledgement: { policy_version: DRAFT } })
})

test('an existing user joins a full event’s waitlist, and is then shown as already on it', async ({ page }) => {
  await atConfirmation(page, 17, 'e2e-waitlist')
  await expect(page.getByText(/All places are taken; you can join the waitlist\./)).toBeVisible()
  await page.getByLabel(/I have read and acknowledge/).check()
  await page.getByRole('button', { name: 'Join waitlist' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'You’re on the waitlist' })).toBeFocused()

  await page.goto(destination('e2e-waitlist'))
  await expect(page.getByRole('heading', { level: 1, name: 'You’re on the waitlist' })).toBeVisible()
  await expect(page.getByText(/You are already registered for this event\./)).toBeVisible()
  await expect(page.getByRole('checkbox')).toHaveCount(0) // R-5: no form, no re-acknowledgement
})

test('signed in, a full event without a waitlist, an uncovered event and a closed one offer nothing to submit', async ({ page }) => {
  // Their bridge offers no sign-in (F-1), so the person is already signed in.
  await page.goto('/auth/sign-in?intent=academy.event.register&slug=e2e-full')
  await signIn(page, account(18))
  await expect(page).toHaveURL(destination('e2e-full'))
  await expect(page.getByRole('heading', { level: 1, name: 'Full' })).toBeVisible()
  await expect(page.getByRole('checkbox')).toHaveCount(0)
  await expect(page.getByRole('button', { name: /Confirm|Join/ })).toHaveCount(0)
  for (const [slug, heading] of [['e2e-uncovered', 'Registration not available'], ['e2e-closed', 'Registration closed']]) {
    await page.goto(destination(slug))
    await expect(page.getByRole('heading', { level: 1, name: heading })).toBeVisible()
    await expect(page.getByRole('checkbox')).toHaveCount(0)
  }
})

// F-1 (Issue #106): an event that cannot be registered for offers neither
// sign-in nor account creation for it, by its bridge or by a direct
// /auth/register entry, and its intent is dropped.
const INELIGIBLE = [
  ['e2e-closed', 'Registration closed'],
  ['e2e-uncovered', 'Registration not available'],
  ['e2e-full', 'Full'],
  [admin.roster_cancelled_event.slug, 'Cancelled'],
]
// The page itself offers neither; the application header's general Sign in is
// not this event's route.
const noAccountRoute = async page => {
  await expect(page.locator('main a[href^="/auth/sign-in"], main a[href^="/auth/register"]')).toHaveCount(0)
  await expect(page.locator('form')).toHaveCount(0)
}

test('the bridge for a closed, uncovered, full or cancelled event states it, offers no account route and drops the intent (F-1)', async ({ page }) => {
  for (const [slug, heading] of INELIGIBLE) {
    await page.goto(entry(slug))
    await expect(page).toHaveURL(destination(slug))
    await expect(page.getByRole('heading', { level: 1, name: heading })).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Continue with WOLVSTREET' })).toHaveCount(0)
    await noAccountRoute(page)
    await expect(page.getByRole('link', { name: 'View the event' })).toHaveAttribute('href', `/academy/events/${slug}`)
    await expect(page.getByRole('link', { name: 'See other Academy events' })).toBeVisible()
    await expect.poll(() => stored(page)).toBeNull()
  }
  await page.goto(entry('e2e-no-such-event'))
  await expect(page.getByRole('heading', { level: 1, name: 'This event isn’t available' })).toBeVisible()
  await noAccountRoute(page)
  await expect.poll(() => stored(page)).toBeNull()
})

test('a direct /auth/register entry for an event that cannot be registered for shows no form (F-1)', async ({ page }) => {
  for (const [slug, heading] of [...INELIGIBLE, ['e2e-no-such-event', 'This event isn’t available']]) {
    await page.goto(`/auth/register?intent=academy.event.register&slug=${slug}`)
    await expect(page).toHaveURL('/auth/register')
    await expect(page.getByRole('heading', { level: 1, name: heading })).toBeVisible()
    await expect(page.locator('form')).toHaveCount(0)
    await expect(page.getByLabel('Password', { exact: true })).toHaveCount(0)
    await expect.poll(() => stored(page)).toBeNull()
  }
  // With the intent gone, the page creates a WOLVSTREET ID on its own, for no event.
  await page.goto('/auth/register')
  await expect(page.getByRole('heading', { level: 1, name: 'Create your WOLVSTREET ID' })).toBeVisible()
  await expect(page.getByRole('complementary', { name: 'What you are doing' })).toHaveCount(0)
})

// The server reports an open event as not open while no policy version is
// published (§9.9.2); the harness always publishes the draft, so that answer
// is stood in for here.
async function reportNotOpen(page, slug) {
  await page.route(`**/api/v1/academy/events/${slug}`, async route => {
    const answer = await route.fetch()
    await route.fulfill({ response: answer, json: { ...(await answer.json()), registration_open: false } })
  })
}

test('with no published policy the event is not open: no bridge choices and no account form (F-1)', async ({ page }) => {
  await reportNotOpen(page, 'e2e-open-session')
  await page.goto(entry('e2e-open-session'))
  await expect(page.getByRole('heading', { level: 1, name: 'Registration not yet open' })).toBeVisible()
  await noAccountRoute(page)
  await page.goto('/auth/register?intent=academy.event.register&slug=e2e-open-session')
  await expect(page.getByRole('heading', { level: 1, name: 'Registration not yet open' })).toBeVisible()
  await expect(page.locator('form')).toHaveCount(0)
  await expect.poll(() => stored(page)).toBeNull()
})

test('an event that stops taking registrations during sign-in is stated at the destination, and nothing is sent (F-1)', async ({ page }) => {
  const posts = countPosts(page)
  await page.goto(entry('e2e-open-session'))
  await expect(page.getByRole('heading', { level: 1, name: 'Continue with WOLVSTREET' })).toBeVisible()
  await page.getByRole('main').getByRole('link', { name: 'Sign in' }).click()
  await reportNotOpen(page, 'e2e-open-session') // it closes while the person signs in
  await signIn(page, account(24))
  await expect(page).toHaveURL(destination('e2e-open-session'))
  await expect(page.getByRole('heading', { level: 1, name: 'Registration not yet open' })).toBeVisible()
  await expect(page.getByRole('checkbox')).toHaveCount(0)
  await page.waitForTimeout(500)
  expect(posts.posts).toBe(0)
  expect((await mine(page)).upcoming).toEqual([])
})

test('an event that closes after the confirmation was shown is refused at registration and then stated (F-1)', async ({ page }) => {
  await atConfirmation(page, 25)
  await page.route(`**${REGISTRATIONS}`, route => route.request().method() === 'POST'
    ? route.fulfill({ status: 409, contentType: 'application/json', body: '{"detail":{"code":"academy_registration_closed","message":"x"}}' })
    : route.continue())
  await reportNotOpen(page, 'e2e-open-session')
  await page.getByLabel(/I have read and acknowledge/).check()
  await page.getByRole('button', { name: 'Confirm registration' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Registration not yet open' })).toBeVisible()
  await expect(page.getByRole('status')).toBeVisible()
  await expect(page.getByRole('checkbox')).toHaveCount(0)
  expect((await mine(page)).upcoming).toEqual([])
})

test('a version change between showing and submitting: the wording again, unticked, never resubmitted (O-3)', async ({ page }) => {
  await atConfirmation(page, 19)
  const posts = countPosts(page)
  let discoveries = 0
  page.on('request', req => { if (req.url().endsWith('/api/v1/academy/participation-policy')) discoveries += 1 })
  let refused = false
  await page.route(`**${REGISTRATIONS}`, route => {
    if (route.request().method() !== 'POST' || refused) return route.continue()
    refused = true
    return route.fulfill({ status: 409, contentType: 'application/json', body: '{"detail":{"code":"academy_policy_version_mismatch","message":"x"}}' })
  })
  const box = page.getByLabel(/I have read and acknowledge/)
  await box.check()
  await page.getByRole('button', { name: 'Confirm registration' }).click()
  await expect(page.getByRole('status')).toHaveText('The participation information has changed. Please review it again.')
  await expect.poll(() => discoveries).toBe(1)
  await expect(page.getByRole('heading', { level: 2, name: 'Before you register' })).toBeVisible()
  await expect(box).not.toBeChecked()
  await expect(page.getByRole('button', { name: 'Confirm registration' })).toBeDisabled()
  await page.waitForTimeout(1_000)
  expect(posts.posts).toBe(1) // never resubmitted by itself

  await box.check()
  await page.getByRole('button', { name: 'Confirm registration' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'You’re registered' })).toBeVisible()
  expect(posts.posts).toBe(2)
})

for (const [label, n, answer] of [
  ['an unknown policy version (P-3)', 20, { status: 200, body: JSON.stringify({ policy: 'academy_participation', version: 'draft-other' }) }],
  ['an unpublished policy (O-4)', 23, { status: 503, body: '{"detail":{"code":"academy_registration_unavailable","message":"x"}}' }],
]) {
  test(`${label} shows no wording, sends nothing and still consumes the intent`, async ({ page }) => {
    await page.route('**/api/v1/academy/participation-policy', route => route.fulfill({
      contentType: 'application/json', headers: { 'Cache-Control': 'no-store' }, ...answer,
    }))
    const posts = countPosts(page)
    await atConfirmation(page, n)
    await expect(page.getByText('Registration isn’t available right now.')).toBeVisible()
    await expect(page.getByRole('checkbox')).toHaveCount(0)
    await expect(page.getByText(/Before you register|Unreviewed development draft/)).toHaveCount(0)
    await expect.poll(() => stored(page)).toBeNull() // a stale intent cannot resume here later
    await page.waitForTimeout(500)
    expect(posts.posts).toBe(0)
  })
}

test('verifying on another device: sign-in there lands home with a way back, and nothing is registered', async ({ page, browser, request }) => {
  await page.goto(entry('e2e-open-session'))
  await page.getByRole('main').getByRole('link', { name: 'Create WOLVSTREET ID' }).click()
  const address = newAddress('crossdevice')
  await createAccount(page, address)

  const other = await browser.newContext() // another device: no intent in its storage
  const phone = await other.newPage()
  await verify(phone, await verificationLink(request, address))
  await phone.goto('/auth/sign-in')
  await signIn(phone, address, CANDIDATE)
  await expect(phone).toHaveURL('/account')
  await expect(phone.getByText(/If you were registering for an event, open it again: registration is complete only once you confirm it\./)).toBeVisible()
  await expect(phone.getByRole('region', { name: 'Explore WOLVSTREET' }).getByRole('link', { name: 'Explore Academy' })).toBeVisible() // one of four peers (Issue #130)
  await expect(phone.getByRole('region', { name: 'Your Academy events' })).toContainText('You have no upcoming Academy events.') // Issue #132, D-2
  expect(await mine(phone)).toEqual({ upcoming: [], past: [], cancelled: [] })
  await other.close()
})

test('an ended session at confirmation: nothing registered, sign in again from the bridge (O-9)', async ({ page }) => {
  await atConfirmation(page, 21)
  await page.getByLabel(/I have read and acknowledge/).check()
  const unauthenticated = { status: 401, contentType: 'application/json', body: '{"detail":{"code":"authentication_required","message":"x"}}' }
  await page.route(`**${REGISTRATIONS}`, route => route.fulfill(unauthenticated))
  await page.route('**/api/v1/auth/me', route => route.fulfill(unauthenticated))
  await page.getByRole('button', { name: 'Confirm registration' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Continue with WOLVSTREET' })).toBeVisible()
  await expect(page.getByRole('status')).toHaveText('Your session has ended. Nothing was registered. Sign in to continue.')
  await expect(page.getByRole('main').getByRole('link', { name: 'Sign in' })).toHaveAttribute('href', '/auth/sign-in?intent=academy.event.register&slug=e2e-open-session')
})

test('the confirmation works with the keyboard alone and fits a 320px screen', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 800 })
  await atConfirmation(page, 22)
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  const box = page.getByLabel(/I have read and acknowledge/)
  await box.focus()
  await page.keyboard.press('Space')
  await expect(box).toBeChecked()
  await page.keyboard.press('Tab')
  await expect(page.getByRole('button', { name: 'Confirm registration' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { level: 1, name: 'You’re registered' })).toBeFocused()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
})
