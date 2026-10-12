import { expect, test } from '@playwright/test'
import identity from './identity.json' with { type: 'json' }

// Issue #98 slice B: registration (intent-gated), check-email/resend and
// verification, in a real browser against the real API. Verification email
// goes through the backend's own worker and local SMTP catcher provider to
// the catcher in e2e/backend.py; that proves the local provider path, not
// production delivery, which has no vendor yet. Interception is used only to
// stand in for answers that are impractical to cause (an outage, a throttle,
// a changed consent version); every success is the backend's own.

const KEY = 'wolvstreet.intent'
// The intent names a seeded event open for registration: the form is shown
// only for one (F-1, Issue #106; the closed cases are in academy.spec.js).
const SLUG = 'e2e-open-session'
const ENTRY = `?intent=academy.event.register&slug=${SLUG}`
const MAILBOX = 'http://127.0.0.1:8025/'
const CANDIDATE = 'e2e-only-candidate-password-river'
const account = n => identity.email.replace('{n}', String(n))
let sequence = 0
const newAddress = tag => `e2e.new.${tag}.${Date.now()}.${(sequence += 1)}@example.com`
const stored = page => page.evaluate(key => localStorage.getItem(key), KEY)

// WOLVS_E2E_REQUEST_LOG=1 (a diagnostic run only, Issue #98 /auth/me stall;
// off by default): the browser's side of every /api request and every
// navigation, with a UTC timestamp, to correlate with the Vite proxy and the
// backend logs. Method and path only.
if (process.env.WOLVS_E2E_REQUEST_LOG === '1') {
  test.beforeEach(({ page }) => {
    const log = (event, req) => {
      const url = new URL(req.url())
      if (url.pathname.startsWith('/api/')) console.error(`[e2e-browser] ${new Date().toISOString()} ${event} ${req.method()} ${url.pathname}`)
    }
    page.on('request', req => log('request', req))
    page.on('response', res => log(`response ${res.status()}`, res.request()))
    page.on('requestfinished', req => log('finished', req))
    page.on('requestfailed', req => log(`failed ${req.failure()?.errorText}`, req))
    page.on('framenavigated', frame => { if (frame === page.mainFrame()) console.error(`[e2e-browser] ${new Date().toISOString()} navigated ${new URL(frame.url()).pathname}`) })
  })
}

// The verification link the worker sent to `address`, as a path.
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

async function fillRegistration(page, { name = 'New Person', email, password = CANDIDATE, consent = true }) {
  await page.getByLabel('Full name').fill(name)
  await page.getByLabel('Email', { exact: true }).fill(email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  if (consent) {
    await page.getByLabel(/Terms of Service, version/).check()
    await page.getByLabel(/Privacy Policy, version/).check()
  }
}

const eventContext = page => page.getByRole('complementary', { name: 'What you are doing' })

test('the form creates a WOLVSTREET ID with or without an intent; only a valid intent adds the event', async ({ page }) => {
  await page.goto('/auth/register')
  await expect(page.getByRole('heading', { level: 1, name: 'Create your WOLVSTREET ID' })).toBeVisible()
  await expect(page.getByText('Your WOLVSTREET ID establishes who you are across WOLVSTREET. It does not register you for anything.', { exact: false })).toBeVisible()
  await expect(eventContext(page)).toHaveCount(0)

  await page.goto('/auth/register?intent=academy.event.register&slug=Not_Valid')
  await expect(page).toHaveURL('/auth/register')
  await expect(page.getByRole('heading', { level: 1, name: 'Create your WOLVSTREET ID' })).toBeVisible()
  await expect(eventContext(page)).toHaveCount(0)

  await page.goto(`/auth/register${ENTRY}`)
  await expect(page).toHaveURL('/auth/register')
  await expect(page.getByRole('heading', { level: 1, name: 'Create your WOLVSTREET ID' })).toBeVisible()
  await expect(eventContext(page)).toContainText('E2E Open Session')

  // Visiting without intent parameters keeps it; visible cancellation drops
  // the event and keeps the form.
  await page.goto('/auth/register')
  await expect(eventContext(page)).toContainText('E2E Open Session')
  await page.getByRole('button', { name: 'Cancel' }).click()
  await expect(eventContext(page)).toHaveCount(0)
  await expect(page.getByRole('heading', { level: 1, name: 'Create your WOLVSTREET ID' })).toBeVisible()
  expect(await stored(page)).toBeNull()
})

test('an expired intent no longer carries the event', async ({ page }) => {
  await page.clock.install()
  await page.goto(`/auth/register${ENTRY}`)
  await expect(eventContext(page)).toContainText('E2E Open Session')
  await page.clock.fastForward(61 * 60 * 1000)
  await page.goto('/auth/register')
  await expect(page.getByRole('heading', { level: 1, name: 'Create your WOLVSTREET ID' })).toBeVisible()
  await expect(eventContext(page)).toHaveCount(0)
  expect(await stored(page)).toBeNull()
})

test('consent discovery fails closed: unpublished or unreachable versions never allow a submission', async ({ page }) => {
  await page.route('**/api/v1/auth/registration-terms', route => route.fulfill({ status: 503, contentType: 'application/json', body: '{"detail":{"code":"registration_unavailable","message":"x"}}' }))
  await page.goto(`/auth/register${ENTRY}`)
  await expect(page.getByText('Registration is not available yet: the Terms of Service and Privacy Policy are not published.')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Create WOLVSTREET ID' })).toBeDisabled()
  await expect(page.getByLabel('Email', { exact: true })).toBeDisabled()
  await expect(page.getByRole('checkbox')).toHaveCount(0)

  await page.unroute('**/api/v1/auth/registration-terms')
  await page.route('**/api/v1/auth/registration-terms', route => route.abort('internetdisconnected'))
  await page.reload()
  await expect(page.getByText('could not be loaded, so registration cannot continue')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Create WOLVSTREET ID' })).toBeDisabled()

  await page.unroute('**/api/v1/auth/registration-terms')
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page.getByLabel('I accept the WOLVSTREET Terms of Service, version terms-e2e-1.')).toBeVisible()
  await expect(page.getByLabel('I accept the WOLVSTREET Privacy Policy, version privacy-e2e-1.')).toBeVisible()
  await expect(page.getByLabel(/Terms of Service/)).not.toBeChecked()
  await expect(page.getByRole('button', { name: 'Create WOLVSTREET ID' })).toBeEnabled()
})

test('register → check-email → the emailed link in another tab → verify → sign in, with the intent untouched', async ({ page, context, request }) => {
  const address = newAddress('journey')
  await page.goto(`/auth/register${ENTRY}`)
  const intent = await stored(page)
  await fillRegistration(page, { email: address })
  const sent = page.waitForRequest(req => req.url().endsWith('/api/v1/auth/register') && req.method() === 'POST')
  await page.getByRole('button', { name: 'Create WOLVSTREET ID' }).click()
  expect((await sent).postDataJSON()).toEqual({
    email: address, password: CANDIDATE, full_name: 'New Person',
    accepted_terms_of_service_version: 'terms-e2e-1', accepted_privacy_policy_version: 'privacy-e2e-1',
  })

  await expect(page).toHaveURL('/auth/check-email')
  await expect(page.getByRole('heading', { level: 1, name: 'Verify your email address' })).toBeVisible()
  await expect(page.getByText(/^Registration received\./)).toBeVisible()
  await expect(page.getByLabel('Email', { exact: true })).toHaveValue(address)
  // The address is in page memory only: not the URL, history, or storage.
  expect(await page.evaluate(() => [JSON.stringify(history.state), sessionStorage.length, localStorage.length, document.cookie]))
    .toEqual([expect.not.stringContaining('@'), 0, 1, ''])
  expect(await stored(page)).toBe(intent)

  const link = await verificationLink(request, address)
  const verification = await context.newPage()
  await verification.goto(link)
  await expect(verification).toHaveURL('/auth/verify') // the token has left the address bar
  expect(await verification.evaluate(() => [location.hash, JSON.stringify(history.state)]))
    .toEqual(['', expect.not.stringContaining(link.split('=')[1])])
  expect(await stored(verification)).toBe(intent)

  await verification.getByLabel('Password', { exact: true }).fill('not-the-candidate-password')
  await verification.getByRole('button', { name: 'Verify email address' }).click()
  await expect(verification.getByText('This verification link is invalid or has expired, or the password is not the one you chose when you registered.')).toBeVisible()
  await expect(verification.locator('.ws-form-error')).toBeFocused()
  await expect(verification.getByLabel('Password', { exact: true })).toHaveValue('')

  await verification.getByLabel('Password', { exact: true }).fill(CANDIDATE)
  await verification.getByRole('button', { name: 'Verify email address' }).click()
  await expect(verification.getByRole('heading', { level: 1, name: 'Email address verified' })).toBeFocused()
  // Verification creates no session.
  expect((await context.cookies()).some(cookie => cookie.name === '__Host-wolvstreet_session')).toBe(false)
  expect(await stored(verification)).toBe(intent)

  // Reloading cannot reuse the link: it was never kept.
  await verification.reload()
  await expect(verification.getByRole('heading', { level: 1, name: 'Verification link not available' })).toBeVisible()

  await verification.goto('/auth/sign-in')
  await verification.getByLabel('Email', { exact: true }).fill(address)
  await verification.getByLabel('Password', { exact: true }).fill(CANDIDATE)
  await verification.getByRole('button', { name: 'Sign in' }).click()
  // The intent resumes to its destination (Issue #106 Slice D-b), which asks
  // for the confirmation and so consumes it; nothing is registered by
  // resuming. Registering is proven in academy.spec.js.
  await expect(verification).toHaveURL(`/my-academy/register/${SLUG}`)
  await expect(verification.getByRole('heading', { level: 1, name: 'Confirm your registration' })).toBeVisible()
  await expect.poll(() => stored(verification)).toBeNull()
})

test('an existing address gets the same answer, and the form works with the keyboard alone', async ({ page }) => {
  await page.goto(`/auth/register${ENTRY}`)
  await expect(page.getByLabel('Full name')).toBeEnabled()
  await page.getByLabel('Full name').focus()
  await page.keyboard.type('Someone Else')
  await page.keyboard.press('Tab')
  await expect(page.getByLabel('Email', { exact: true })).toBeFocused()
  await page.keyboard.type(account(1)) // an ACTIVE identity
  await page.keyboard.press('Tab')
  await expect(page.getByLabel('Password', { exact: true })).toBeFocused()
  await page.keyboard.type(CANDIDATE)
  await page.keyboard.press('Tab')
  await expect(page.getByLabel(/Terms of Service/)).toBeFocused()
  await page.keyboard.press('Space')
  await page.keyboard.press('Tab')
  await page.keyboard.press('Space')
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL('/auth/check-email')
  await expect(page.getByText(/^Registration received\./)).toBeVisible()
})

test('registration refusals: field errors, a changed consent version, a throttle and an outage', async ({ page }) => {
  await page.goto(`/auth/register${ENTRY}`)

  // The real password policy.
  await fillRegistration(page, { email: newAddress('weak'), password: 'short' })
  await page.getByRole('button', { name: 'Create WOLVSTREET ID' }).click()
  await expect(page.locator('.ws-form-error')).toBeFocused()
  await expect(page.getByLabel('Password', { exact: true })).toHaveAttribute('aria-invalid', 'true')
  await expect(page.getByLabel('Password', { exact: true })).toHaveValue('')
  await expect(page.locator('.ws-field-error')).toHaveCount(1)

  // The real address validation (the browser accepts it; the backend does not).
  await page.getByLabel('Email', { exact: true }).fill('person@localhost')
  await page.getByLabel('Password', { exact: true }).fill(CANDIDATE)
  await page.getByRole('button', { name: 'Create WOLVSTREET ID' }).click()
  await expect(page.getByLabel('Email', { exact: true })).toHaveAttribute('aria-invalid', 'true')
  await expect(page.getByLabel('Email', { exact: true })).toHaveValue('person@localhost')

  // Consent versions changed between discovery and submission.
  let discoveries = 0
  page.on('request', req => { if (req.url().endsWith('/api/v1/auth/registration-terms')) discoveries += 1 })
  await page.route('**/api/v1/auth/register', route => route.fulfill({ status: 422, contentType: 'application/json', body: '{"detail":{"code":"consent_version_mismatch","message":"x"}}' }))
  await fillRegistration(page, { email: newAddress('consent') })
  await page.getByRole('button', { name: 'Create WOLVSTREET ID' }).click()
  await expect(page.getByText('The Terms of Service or Privacy Policy has changed. Review the current versions and accept them again.')).toBeVisible()
  await expect.poll(() => discoveries).toBe(1)
  await expect(page.getByLabel(/Terms of Service, version/)).not.toBeChecked()
  await expect(page.getByLabel(/Privacy Policy, version/)).not.toBeChecked()

  // A throttle: the wait is shown and nothing is retried by itself.
  await page.unroute('**/api/v1/auth/register')
  let posts = 0
  await page.route('**/api/v1/auth/register', route => {
    posts += 1
    return route.fulfill({ status: 429, headers: { 'Retry-After': '30' }, contentType: 'application/json', body: '{"detail":{"code":"registration_throttled","message":"x"}}' })
  })
  await fillRegistration(page, { email: newAddress('throttle') })
  await page.getByRole('button', { name: 'Create WOLVSTREET ID' }).click()
  await expect(page.getByText(/^Try again in \d+ s$/)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Create WOLVSTREET ID' })).toBeDisabled()
  await page.waitForTimeout(1_500)
  expect(posts).toBe(1)

  // An outage. The routes change before the reload, never while the reloaded
  // page's first requests are in flight: changing interception then can
  // leave a request unanswered (Issue #98, the /auth/me stall).
  await page.unroute('**/api/v1/auth/register')
  await page.route('**/api/v1/auth/register', route => route.fulfill({ status: 503, contentType: 'application/json', body: '{"detail":{"code":"internal_error","message":"x"}}' }))
  await page.reload()
  await fillRegistration(page, { email: newAddress('outage') })
  await page.getByRole('button', { name: 'Create WOLVSTREET ID' }).click()
  await expect(page.getByText('WOLVSTREET could not be reached. Check your connection and try again.')).toBeVisible()
  await expect(page).toHaveURL('/auth/register')
})

test('check-email works without an intent or session; resend is explicit and generic', async ({ page }) => {
  await page.goto('/auth/check-email')
  await expect(page.getByRole('heading', { level: 1, name: 'Verify your email address' })).toBeVisible()
  await expect(page.getByLabel('Email', { exact: true })).toHaveValue('') // nothing remembered across a direct visit

  let posts = 0
  page.on('request', req => { if (req.url().endsWith('/api/v1/auth/resend-verification')) posts += 1 })
  await page.waitForTimeout(500)
  expect(posts).toBe(0) // never by itself

  const answers = []
  for (const address of [account(5), 'nobody.at.all@example.com']) {
    await page.getByLabel('Email', { exact: true }).fill(address)
    await page.getByRole('button', { name: 'Request a new link' }).click()
    const status = page.getByRole('status')
    await expect(status).toHaveText(/^Request received\./)
    answers.push(await status.textContent())
  }
  expect(answers[0]).toBe(answers[1]) // the same for every address
  expect(posts).toBe(2)

  await page.route('**/api/v1/auth/resend-verification', route => route.fulfill({ status: 429, headers: { 'Retry-After': '20' }, contentType: 'application/json', body: '{"detail":{"code":"resend_verification_throttled","message":"x"}}' }))
  await page.getByRole('button', { name: 'Request a new link' }).click()
  await expect(page.getByText('Too many requests from this connection. Try again when the timer ends.')).toBeVisible()
  await expect(page.locator('.ws-form-error')).toBeFocused()
  await expect(page.getByRole('button', { name: 'Request a new link' })).toBeDisabled()
  await page.waitForTimeout(1_500)
  expect(posts).toBe(3)

  // Routes change before the reload (see the registration outage above).
  await page.unroute('**/api/v1/auth/resend-verification')
  await page.route('**/api/v1/auth/resend-verification', route => route.abort('internetdisconnected'))
  await page.reload()
  await page.getByLabel('Email', { exact: true }).fill(account(5))
  await page.getByRole('button', { name: 'Request a new link' }).click()
  await expect(page.getByText('WOLVSTREET could not be reached. Check your connection and try again.')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Request a new link' })).toBeEnabled()
})

test('verification: only the fragment counts; every refusal is one answer; throttle and outage', async ({ page }) => {
  await page.goto('/auth/verify')
  await expect(page.getByRole('heading', { level: 1, name: 'Verification link not available' })).toBeVisible()
  await page.goto('/auth/verify?token=abc') // a query string is not the link format
  await expect(page.getByRole('heading', { level: 1, name: 'Verification link not available' })).toBeVisible()

  // The real backend: an unknown token.
  await page.goto('/auth/verify#token=e2e-unknown-token-value')
  await expect(page).toHaveURL('/auth/verify')
  await page.getByLabel('Password', { exact: true }).fill(CANDIDATE)
  await page.getByRole('button', { name: 'Verify email address' }).click()
  await expect(page.getByText('This verification link is invalid or has expired, or the password is not the one you chose when you registered.')).toBeVisible()

  let posts = 0
  await page.route('**/api/v1/auth/verify-email', route => {
    posts += 1
    return route.fulfill({ status: 429, headers: { 'Retry-After': '15' }, contentType: 'application/json', body: '{"detail":{"code":"email_verification_throttled","message":"x"}}' })
  })
  await page.getByLabel('Password', { exact: true }).fill(CANDIDATE)
  await page.getByRole('button', { name: 'Verify email address' }).click()
  await expect(page.getByText('Too many verification attempts from this connection. Try again when the timer ends.')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Verify email address' })).toBeDisabled()
  await expect(page.getByLabel('Password', { exact: true })).toHaveValue('')
  await page.waitForTimeout(1_500)
  expect(posts).toBe(1)

  await page.unroute('**/api/v1/auth/verify-email')
  await page.route('**/api/v1/auth/verify-email', route => route.fulfill({ status: 502, body: 'Bad gateway' }))
  await page.goto('/auth/verify#token=e2e-another-token')
  await page.getByLabel('Password', { exact: true }).fill(CANDIDATE)
  await page.getByRole('button', { name: 'Verify email address' }).click()
  await expect(page.getByText('WOLVSTREET could not be reached. Check your connection and try again.')).toBeVisible()
})

// F1 (Issue #98 smoke test): a link opened in a tab already on /auth/verify
// is a fragment-only navigation, so the page is not reloaded. Each new link
// must replace the page's state, never be dropped.
test('a second link opened in the same verify tab replaces the page state', async ({ page, request }) => {
  const register = async address => {
    const answer = await request.post('/api/v1/auth/register', {
      headers: { Origin: 'http://localhost:5174' },
      data: { email: address, password: CANDIDATE, full_name: 'Link Person', accepted_terms_of_service_version: 'terms-e2e-1', accepted_privacy_policy_version: 'privacy-e2e-1' },
    })
    expect(answer.status()).toBe(202)
    return verificationLink(request, address)
  }
  const [first, second] = [await register(newAddress('link-a')), await register(newAddress('link-b'))]
  const sameDocument = async () => expect(await page.evaluate(() => window.__sameDocument)).toBe(true)
  const heading = name => expect(page.getByRole('heading', { level: 1, name })).toBeVisible()

  // From "link not available" (a direct visit, as after a reload).
  await page.goto('/auth/verify')
  await heading('Verification link not available')
  await page.evaluate(() => { window.__sameDocument = true })
  await page.goto(first)
  await sameDocument()
  await expect(page).toHaveURL('/auth/verify')
  await heading('Verify your email address')
  await page.getByLabel('Password', { exact: true }).fill(CANDIDATE)
  await page.getByRole('button', { name: 'Verify email address' }).click()
  await heading('Email address verified')

  // From "verified": a different, valid, unused link.
  await page.goto(second)
  await sameDocument()
  await expect(page).toHaveURL('/auth/verify')
  await heading('Verify your email address')
  // A failure, then the same link again: a fresh page, not the old error.
  await page.getByLabel('Password', { exact: true }).fill('not-the-candidate-password')
  await page.getByRole('button', { name: 'Verify email address' }).click()
  await expect(page.locator('.ws-form-error')).toBeVisible()
  await page.goto(second)
  await sameDocument()
  await expect(page.locator('.ws-form-error')).toHaveCount(0)
  await page.getByLabel('Password', { exact: true }).fill(CANDIDATE)
  await page.getByRole('button', { name: 'Verify email address' }).click()
  await heading('Email address verified')

  // A malformed link replaces the state too: unavailable, not a stale success.
  await page.goto('/auth/verify#token=has space')
  await sameDocument()
  await heading('Verification link not available')
  expect(await page.evaluate(() => [location.hash, sessionStorage.length, Object.keys(localStorage)])).toEqual(['', 0, []])
})

test('signing in before verifying leads to check-email with the address remembered in memory', async ({ page, request }) => {
  const address = newAddress('pending')
  await page.goto(`/auth/register${ENTRY}`)
  await fillRegistration(page, { email: address })
  await page.getByRole('button', { name: 'Create WOLVSTREET ID' }).click()
  await expect(page).toHaveURL('/auth/check-email')
  await verificationLink(request, address) // the worker has processed it

  await page.goto('/auth/sign-in') // a full load: page memory is gone
  await page.getByLabel('Email', { exact: true }).fill(address)
  await page.getByLabel('Password', { exact: true }).fill(CANDIDATE)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByText(/must be verified before you can sign in/)).toBeVisible()
  await page.getByRole('link', { name: 'Request a new verification link' }).click()
  await expect(page).toHaveURL('/auth/check-email')
  await expect(page.getByLabel('Email', { exact: true })).toHaveValue(address)
})

test('a signed-in visitor is sent on from registration but may still use check-email and verify', async ({ page }) => {
  await page.goto('/auth/sign-in')
  await page.getByLabel('Email', { exact: true }).fill(account(9))
  await page.getByLabel('Password', { exact: true }).fill(identity.password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page).toHaveURL('/account')
  await page.goto(`/auth/register${ENTRY}`)
  await expect(page).toHaveURL(`/my-academy/register/${SLUG}`) // the intent's destination
  await page.goto('/auth/check-email')
  await expect(page.getByRole('heading', { level: 1, name: 'Verify your email address' })).toBeVisible()
  await page.goto('/auth/verify#token=e2e-signed-in-token')
  await expect(page.getByLabel('Password', { exact: true })).toBeVisible()
})
