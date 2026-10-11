import assert from 'node:assert/strict'
import { after, afterEach, before, test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { createServer } from 'vite'
import { listMyRegistrations, registerForEvent } from '../src/api/academy.js'
import { canConfirm, confirmLabel, existingRegistration, REGISTRATION_COPY, registrationRefusal, registrationResult } from '../src/components/academy/registration.js'
import { intentDestination, registrationEntry, registrationPath } from '../src/intent/returnIntent.js'

// The Academy event-registration destination (Issue #106 Slice D-b): its
// decisions, its API calls and its rendered states. Interaction (ticking,
// refusals, resumption) is proven in the browser suite (e2e/academy.spec.js).

let server
let load
before(async () => {
  server = await createServer({
    root: fileURLToPath(new URL('..', import.meta.url)),
    cacheDir: fileURLToPath(new URL('../node_modules/.vite-test-registration', import.meta.url)),
    logLevel: 'error',
    server: { middlewareMode: true, ws: false },
    appType: 'custom',
    optimizeDeps: { noDiscovery: true, include: [] },
  })
  load = path => server.ssrLoadModule(path)
})
after(() => server?.close())

const realFetch = globalThis.fetch
afterEach(() => { globalThis.fetch = realFetch })

const text = html => html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim()
const inRouter = (node, path = '/my-academy/register/risk-fundamentals') => renderToStaticMarkup(createElement(MemoryRouter, { initialEntries: [path] }, node))

const event = (overrides = {}) => ({
  id: 'e1', slug: 'risk-fundamentals', title: 'Risk Management Fundamentals', summary: null, event_type: 'open_session',
  status: 'published', delivery_mode: 'online', timezone: 'Asia/Kolkata', starts_at: '2026-11-10T13:00:00', ends_at: '2026-11-10T14:30:00',
  registration_opens_at: null, registration_closes_at: null, registration_open: true, capacity_state: 'available',
  participation_policy: 'academy_participation', published_at: '2026-09-01T00:00:00', cancelled_at: null, cancellation_reason: null,
  completed_at: null, description: null, sessions: [], ...overrides,
})
const registration = (overrides = {}) => ({ id: 'r1', event_id: 'e1', status: 'confirmed', acknowledgement: null, ...overrides })

test('the intent resumes to the destination, and the public action enters it with the event’s intent', () => {
  assert.equal(registrationPath('risk-fundamentals'), '/my-academy/register/risk-fundamentals')
  assert.equal(intentDestination({ kind: 'academy.event.register', params: { slug: 'risk-fundamentals' } }), '/my-academy/register/risk-fundamentals')
  assert.equal(registrationEntry('risk-fundamentals'), '/my-academy/register/risk-fundamentals?intent=academy.event.register&slug=risk-fundamentals')
  assert.equal(registrationEntry('risk-fundamentals', '/auth/sign-in'), '/auth/sign-in?intent=academy.event.register&slug=risk-fundamentals')
  for (const slug of ['../admin', '//evil.example', 'Risk', '', null]) assert.throws(() => registrationPath(slug), slug)
})

test('a confirmation exists only for a live, open event with a place or a waitlist (R-7a)', () => {
  assert.equal(canConfirm(event()), true)
  assert.equal(canConfirm(event({ capacity_state: 'unlimited' })), true)
  assert.equal(canConfirm(event({ capacity_state: 'waitlist' })), true)
  assert.equal(canConfirm(event({ capacity_state: 'full' })), false, 'full without a waitlist: nothing to submit')
  assert.equal(canConfirm(event({ registration_open: false })), false)
  assert.equal(canConfirm(event({ status: 'cancelled' })), false)
  assert.equal(canConfirm(null), false)
  assert.equal(confirmLabel(event()), 'Confirm registration')
  assert.equal(confirmLabel(event({ capacity_state: 'waitlist' })), 'Join waitlist')
})

test('the caller’s own registration for the event: active, re-activatable or none (R-5, R-6)', () => {
  const mine = (upcoming = [], cancelled = [], past = []) => ({ upcoming, past, cancelled })
  assert.deepEqual(existingRegistration(mine([registration()]), 'e1'), { kind: 'active', registration: registration() })
  assert.equal(existingRegistration(mine([registration({ status: 'waitlisted' })]), 'e1').kind, 'active')
  assert.equal(existingRegistration(mine([], [registration({ status: 'cancelled' })]), 'e1').kind, 'cancelled')
  assert.equal(existingRegistration(mine([registration({ event_id: 'other' })]), 'e1').kind, 'none', 'another event’s registration is not this one')
  assert.equal(existingRegistration(mine([], [registration({ status: 'confirmed' })]), 'e1').kind, 'active', 'an active registration under a cancelled event still counts as active')
  for (const odd of [null, undefined, {}, { upcoming: 'x' }]) assert.equal(existingRegistration(odd, 'e1').kind, 'none')
})

test('refusals are read from status and code only (O-3 to O-10)', () => {
  const kind = (status, code, message = 'ignored') => registrationRefusal({ status, code, message }).kind
  assert.equal(kind(409, 'academy_policy_version_mismatch'), 'mismatch')
  assert.equal(kind(503, 'academy_registration_unavailable'), 'unavailable')
  for (const code of ['academy_event_not_registrable', 'academy_registration_closed', 'academy_registration_not_open']) assert.equal(kind(409, code), 'changed', code)
  assert.equal(kind(409, 'academy_event_full'), 'full')
  assert.equal(kind(404, 'academy_event_not_found'), 'not-found')
  assert.equal(kind(409, 'academy_participant_suspended'), 'restricted')
  assert.equal(kind(409, 'academy_inactive_user'), 'restricted')
  assert.equal(kind(401, 'authentication_required'), 'session-ended')
  for (const [status, code] of [[422, ''], [0, ''], [500, ''], [502, ''], [409, 'something_new'], [503, 'internal_error']]) {
    assert.equal(kind(status, code), 'failed', `${status} ${code}`)
  }
  assert.equal(kind(409, 'other', 'academy_policy_version_mismatch'), 'failed', 'the message is never read')
  assert.equal(registrationRefusal({ status: 409, code: 'academy_participant_suspended' }).message, REGISTRATION_COPY.restricted)
  assert.doesNotMatch(REGISTRATION_COPY.restricted, /suspend|inactive/i, 'no detail is disclosed')
})

test('results say what the API returned, and nothing for an unknown status', () => {
  assert.equal(registrationResult(registration()).title, 'You’re registered')
  assert.equal(registrationResult(registration({ status: 'waitlisted' })).title, 'You’re on the waitlist')
  assert.equal(registrationResult(registration({ status: 'cancelled' })), null)
  assert.equal(registrationResult(null), null)
})

test('the participant API: the caller’s registrations, and a registration with exactly the shown version', async () => {
  const seen = []
  globalThis.fetch = async (url, init) => { seen.push({ url, init }); return Response.json({ upcoming: [], past: [], cancelled: [] }) }
  await listMyRegistrations()
  assert.equal(seen[0].url, '/api/v1/academy/me/registrations')
  await registerForEvent({ eventId: 'e1', participationPolicyVersion: 'draft-academy-participation' })
  assert.equal(seen[1].url, '/api/v1/academy/me/registrations')
  assert.equal(seen[1].init.method, 'POST')
  assert.deepEqual(JSON.parse(seen[1].init.body), { event_id: 'e1', participation_policy_version: 'draft-academy-participation' })
})

const DRAFT = 'draft-academy-participation'
const ready = version => ({ status: 'ready', policy: { policy: 'academy_participation', version }, reload: () => {} })

test('the confirmation shows the wording for exactly the discovered version, unticked, with the draft marked (R-7, P-4, V-2)', async () => {
  const { Confirmation } = await load('/src/pages/app/EventRegistration.jsx')
  const html = inRouter(createElement(Confirmation, { event: event(), policy: ready(DRAFT), onRegistered() {}, onRefused() {} }))
  assert.equal(html.match(/<h1/g).length, 1)
  assert.match(html, /<h1 id="page-title">Confirm your registration<\/h1>/)
  assert.match(html, /<aside class="ws-intent" aria-label="What you are doing">[\s\S]*Risk Management Fundamentals[\s\S]*Tue 10 Nov 2026 · 18:30–20:00 GMT\+5:30 · Asia\/Kolkata · Online/)
  assert.match(html, /<p class="ws-policy-draft" role="note">Unreviewed development draft — not approved policy\./)
  assert.match(html, /<h2 id="[^"]+">Before you register<\/h2>/)
  assert.match(html, /leveraged or derivative products can result in losses/)
  const checkbox = html.match(/<input [^>]*type="checkbox"[^>]*>/)[0]
  assert.doesNotMatch(checkbox, /checked=""/, 'the acknowledgement starts unticked')
  assert.match(html, /<label for="[^"]+">I have read and acknowledge the participation expectations and risk information above\.<\/label>/)
  assert.match(html, /<button type="submit" class="ws-button" disabled="" aria-describedby="[^"]+-reason">Confirm registration<\/button>/)
  assert.match(text(html), /Tick the box to confirm you have read the information above\./, 'a disabled control says why')
  assert.match(text(html), /Registration is free\./)

  const waitlist = inRouter(createElement(Confirmation, { event: event({ capacity_state: 'waitlist' }), policy: ready(DRAFT), onRegistered() {}, onRefused() {} }))
  assert.match(waitlist, />Join waitlist<\/button>/)
  assert.match(text(waitlist), /All places are taken; you can join the waitlist\./)

  const again = inRouter(createElement(Confirmation, { event: event(), policy: ready(DRAFT), reRegistering: true, onRegistered() {}, onRefused() {} }))
  assert.match(text(again), /Your earlier registration for this event was cancelled\. You can register again\./)
  assert.match(again, /type="checkbox"/, 're-activation asks for the acknowledgement again')
})

test('an unknown, unpublished, loading or failed policy shows no wording and nothing to submit (P-3, O-4, V-2)', async () => {
  const { Confirmation } = await load('/src/pages/app/EventRegistration.jsx')
  const render = policy => inRouter(createElement(Confirmation, { event: event(), policy, onRegistered() {}, onRefused() {} }))
  for (const [label, policy] of [
    ['unknown draft', ready('draft-other')], ['unknown version', ready('2026-11-01')],
    ['unpublished', { status: 'unavailable', policy: null, reload() {} }],
    ['loading', { status: 'loading', policy: null, reload() {} }],
    ['error', { status: 'error', policy: null, reload() {} }],
  ]) {
    const html = render(policy)
    assert.doesNotMatch(html, /type="checkbox"|type="submit"|<form/, `${label}: no form`)
    assert.doesNotMatch(html, /Before you register|leveraged or derivative|Unreviewed development draft/, `${label}: no wording`)
  }
  assert.match(text(render(ready('draft-other'))), /Registration isn’t available right now\./)
  assert.match(text(render({ status: 'unavailable', policy: null, reload() {} })), /Registration isn’t available right now\./)
  assert.match(render({ status: 'error', policy: null, reload() {} }), /<span>Try again<\/span>/)
})

test('the bridge offers two equal choices, each entering with the event’s intent (R-1)', async () => {
  const { RegistrationBridge } = await load('/src/pages/app/EventRegistration.jsx')
  const html = inRouter(createElement(RegistrationBridge, { slug: 'risk-fundamentals' }))
  assert.match(html, /<h1 id="page-title">Continue with WOLVSTREET<\/h1>/)
  assert.match(html, /<a class="ws-button" href="\/auth\/sign-in\?intent=academy\.event\.register&amp;slug=risk-fundamentals"[^>]*>Sign in<\/a>/)
  assert.match(html, /<a class="ws-button ws-button-secondary" href="\/auth\/register\?intent=academy\.event\.register&amp;slug=risk-fundamentals"[^>]*>Create a WOLVSTREET account<\/a>/)
  assert.match(html, /<button type="button" class="ws-text-link"><span>Cancel<\/span><\/button>/)
  assert.match(text(html), /Creating an account or verifying your email address does not register you\./)
  assert.doesNotMatch(html, /type="checkbox"|type="submit"/)
  const ended = inRouter(createElement(RegistrationBridge, { slug: 'risk-fundamentals', sessionEnded: true }))
  assert.match(ended, /role="status">Your session has ended\. Nothing was registered\. Sign in to continue\.</)
})

test('the destination route is on the application host and neutral until the session is known', async () => {
  const { default: App } = await load('/src/app/App.jsx')
  const html = inRouter(createElement(App))
  assert.match(html, /<div class="ws-site ws-app">/, 'inside the application layout')
  assert.match(html, /Checking your session\./)
  assert.doesNotMatch(html, /type="checkbox"/)
  assert.match(inRouter(createElement(App), '/my-academy/register/Not_A_Slug'), /<h1 id="page-title">This event isn’t available<\/h1>/, 'an invalid slug is never sent anywhere')
})

test('loading states are busy, not live regions (A-4)', async () => {
  const source = await (await import('node:fs/promises')).readFile(new URL('../src/pages/app/EventRegistration.jsx', import.meta.url), 'utf8')
  const busy = [...source.matchAll(/<[a-z]+ [^>]*aria-busy="true"[^>]*>/g)].map(([tag]) => tag)
  assert.ok(busy.length >= 2, 'the event and policy loading states are marked busy')
  for (const tag of busy) assert.doesNotMatch(tag, /aria-live|role="status"/, tag)
})
