import { expect, test } from '@playwright/test'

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

  // The keyboard reaches the environments in order from the start of the page's content.
  await page.locator('#main').focus()
  for (const name of ['Explore Academy', 'Explore Lab', 'Explore Floor', 'Explore Mind']) {
    await page.keyboard.press('Tab')
    await expect(page.getByRole('link', { name })).toBeFocused()
  }

  // Narrow screens: one column, in DOM order, with no horizontal scroll.
  for (const width of [375, 320]) {
    await page.setViewportSize({ width, height: 800 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), `${width}px`).toBe(true)
    const tops = await Promise.all(['.ws-auth-head + .ws-auth-line', '#explore-title', '#account-title'].map(sel => page.locator(sel).evaluate(el => el.getBoundingClientRect().top)))
    expect(tops, `${width}px: orientation → Explore → Account`).toEqual([...tops].sort((a, b) => a - b))
  }

  await explore.getByRole('link', { name: 'Explore Lab' }).click()
  await expect(page).toHaveURL('/lab') // the public page (same origin here; VITE_SITE_ORIGIN in a two-host build)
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
