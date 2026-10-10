import { expect, test } from '@playwright/test'
import identity from './identity.json' with { type: 'json' }

// Issue #98 slice C: the D-18 intent module wired into the application host,
// in a real browser against the real API. This proves entry, preservation and
// clearing. Since Issue #106 Slice D-b sign-in resumes to the
// event-registration destination; the slugs here name no seeded event, so the
// destination shows the event as unavailable and never reaches the
// confirmation that consumes the intent. Registration itself is proven in
// academy.spec.js.

const KEY = 'wolvstreet.intent'
const ENTRY = '?intent=academy.event.register&slug=risk-weekend'
const account = n => identity.email.replace('{n}', String(n))
const stored = page => page.evaluate(key => localStorage.getItem(key), KEY)
const record = async page => JSON.parse(await stored(page))

async function signIn(page, email) {
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill(identity.password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page).toHaveURL(/\/(account|my-academy\/register\/[a-z0-9-]+)$/)
}

test('an intent-bearing entry is remembered as the typed record and leaves the address bar', async ({ page }) => {
  await page.goto(`/auth/sign-in${ENTRY}&utm_source=mail`)
  await expect(page).toHaveURL('/auth/sign-in?utm_source=mail')
  const value = await record(page)
  expect(Object.keys(value).sort()).toEqual(['created_at', 'kind', 'params', 'v'])
  expect(value).toMatchObject({ v: 1, kind: 'academy.event.register', params: { slug: 'risk-weekend' } })
  expect(Number.isSafeInteger(value.created_at)).toBe(true)
  // Reloading the cleaned address does not enter it again.
  await page.reload()
  expect((await record(page)).created_at).toBe(value.created_at)
})

test('malformed entries, ordinary pages, the public site and the verification tab never overwrite it', async ({ page, context }) => {
  await page.goto(`/auth/sign-in${ENTRY}`)
  const original = await stored(page)

  await page.goto('/auth/sign-in?intent=academy.event.register&slug=../admin')
  await expect(page).toHaveURL('/auth/sign-in') // stripped, valid or not
  await page.goto('/auth/sign-in?intent=lab.apply&slug=x')
  await page.goto('/account') // an ordinary application page (and an ordinary 401)
  await expect(page).toHaveURL('/auth/sign-in')
  await page.goto('/?intent=academy.event.register&slug=other') // the public site never writes
  await page.goto('/academy')
  expect(await stored(page)).toBe(original)

  // The verification link carries no intent; opened in another tab it changes nothing.
  const verification = await context.newPage()
  await verification.goto('/auth/verify#token=e2e-not-a-real-token')
  await verification.goto('/auth/sign-in')
  expect(await stored(verification)).toBe(original)
  expect(await stored(page)).toBe(original)
})

test('a valid new entry replaces the previous intent', async ({ page }) => {
  await page.goto(`/auth/sign-in${ENTRY}`)
  await page.goto('/auth/sign-in?intent=academy.event.register&slug=options-basics')
  expect((await record(page)).params).toEqual({ slug: 'options-basics' })
})

test('sign-in resumes to the intent’s destination, which keeps the intent until it can confirm', async ({ page }) => {
  await page.goto(`/auth/sign-in${ENTRY}`)
  const original = await stored(page)
  await signIn(page, account(13))
  await expect(page).toHaveURL('/my-academy/register/risk-weekend')
  await expect(page.getByRole('heading', { level: 1, name: 'This event isn’t available' })).toBeVisible()
  expect(await stored(page)).toBe(original)
  // Entry while already signed in, the same.
  await page.goto('/auth/sign-in?intent=academy.event.register&slug=options-basics')
  await expect(page).toHaveURL('/my-academy/register/options-basics')
  expect((await record(page)).params).toEqual({ slug: 'options-basics' })
})

test('only a proven sign-out clears the intent', async ({ page }) => {
  await page.goto(`/auth/sign-in${ENTRY}`)
  await signIn(page, account(14))
  const original = await stored(page)

  await page.route('**/api/v1/auth/logout', route => route.fulfill({ status: 403, contentType: 'application/json', body: '{"detail":{"code":"request_origin_rejected","message":"x"}}' }))
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page.getByRole('status')).toHaveText('Sign-out did not complete. You are still signed in.')
  expect(await stored(page)).toBe(original) // refused

  await page.unroute('**/api/v1/auth/logout')
  await page.route('**/api/v1/auth/logout', route => route.abort('connectionreset'))
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page.getByRole('status')).toHaveText('Sign-out did not complete. You are still signed in.')
  expect(await stored(page)).toBe(original) // ambiguous, settled as still signed in

  await page.unroute('**/api/v1/auth/logout')
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page).toHaveURL('/auth/sign-in')
  expect(await stored(page)).toBeNull() // confirmed
})

test('an ambiguous sign-out that did end the session clears the intent once settled', async ({ page }) => {
  await page.goto(`/auth/sign-in${ENTRY}`)
  await signIn(page, account(15))
  await page.route('**/api/v1/auth/logout', async route => {
    await route.fetch() // the server signs out; the reply is lost
    await route.abort('connectionreset')
  })
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page).toHaveURL('/auth/sign-in')
  expect(await stored(page)).toBeNull()
})

test('an intent expires 60 minutes after it was created, and is deleted when next read', async ({ page }) => {
  await page.clock.install()
  await page.goto(`/auth/sign-in${ENTRY}`)
  expect(await stored(page)).not.toBeNull()
  await page.clock.fastForward(61 * 60 * 1000)
  await signIn(page, account(16)) // sign-in reads the intent for its destination
  expect(await stored(page)).toBeNull()
})
