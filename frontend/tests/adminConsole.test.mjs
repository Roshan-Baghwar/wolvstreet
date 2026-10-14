import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { createServer } from 'vite'

// Milestone B-1 (Issue #106): the ADMIN-only Academy admin console's guard,
// event rules and pages, rendered through Vite's SSR loader like
// appRoutes.test.mjs. Server rendering runs no effects, so no request is
// made here; the browser suite (e2e/admin.spec.js) drives the real API.
let server
let load

before(async () => {
  server = await createServer({
    root: fileURLToPath(new URL('..', import.meta.url)),
    cacheDir: fileURLToPath(new URL('../node_modules/.vite-test', import.meta.url)),
    logLevel: 'error',
    server: { middlewareMode: true, ws: false },
    appType: 'custom',
    optimizeDeps: { noDiscovery: true, include: [] },
  })
  load = path => server.ssrLoadModule(path)
})

after(() => server?.close())

const text = html => html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim()
const person = roles => ({ id: 'u1', email: 'ada@example.test', full_name: 'Ada Example', status: 'active', roles })
const rules = () => load('/src/components/admin/adminEvents.js')

const EVENT = Object.freeze({
  id: '0b6f3c1e-7d2a-4f7e-9a51-2c3d4e5f6a7b', slug: 'market-structure', title: 'Market structure', summary: null, description: null,
  event_type: 'workshop', status: 'draft', delivery_mode: 'online', capacity: 20, waitlist_enabled: false,
  registration_opens_at: null, registration_closes_at: null, timezone: 'Asia/Kolkata', participation_policy: 'academy_participation',
  published_at: null, cancelled_at: null, completed_at: null, cancellation_reason: null,
  created_by_id: 'a', updated_by_id: 'a', created_at: '2026-10-11T06:00:00', updated_at: '2026-10-11T06:00:00',
})

async function renderWithSession(session, path, routes) {
  const { SessionContext } = await load('/src/session/useSession.js')
  const value = { refresh: async () => null, signOut: async () => 'signed-out', ...session }
  return renderToStaticMarkup(createElement(SessionContext.Provider, { value },
    createElement(MemoryRouter, { initialEntries: [path] }, createElement(Routes, null, ...routes))))
}

async function renderAdmin(session, path = '/admin/academy/events') {
  const { default: AdminLayout } = await load('/src/layouts/AdminLayout.jsx')
  return renderWithSession(session, path, [
    createElement(Route, { key: 'admin', path: '/admin', element: createElement(AdminLayout) },
      createElement(Route, { path: '*', element: createElement('p', null, 'ADMIN PAGE') })),
  ])
}

const inRouter = element => renderToStaticMarkup(createElement(MemoryRouter, null, element))

test('only the exact admin role is an admin; staff and mentor inherit nothing', async () => {
  const { isAdmin } = await load('/src/session/roles.js')
  assert.equal(isAdmin(person(['admin'])), true)
  assert.equal(isAdmin(person(['admin', 'staff'])), true)
  for (const roles of [[], ['staff'], ['mentor'], ['staff', 'mentor'], ['Admin'], ['administrator'], 'admin', undefined]) {
    assert.equal(isAdmin(person(roles)), false, JSON.stringify(roles))
  }
  assert.equal(isAdmin(null), false)
})

test('the admin guard: the four session states, then the role', async () => {
  assert.match(await renderAdmin({ status: 'resolving', user: null }), /aria-busy="true"[^>]*><p class="ws-info">Checking your session\./)
  assert.equal(await renderAdmin({ status: 'anonymous', user: null }), '', 'anonymous: the ordinary sign-in redirect')
  const unavailable = await renderAdmin({ status: 'unavailable', user: null })
  assert.match(unavailable, /Not available/)
  assert.match(unavailable, /Try again/)
  assert.doesNotMatch(unavailable, /ADMIN PAGE/)
  for (const roles of [[], ['staff'], ['mentor'], ['staff', 'mentor']]) {
    const html = await renderAdmin({ status: 'authenticated', user: person(roles) })
    assert.match(text(html), /Not available This area isn’t available to your account\. Your WOLVSTREET/, JSON.stringify(roles))
    assert.match(html, /href="\/account"/)
    assert.doesNotMatch(html, /ADMIN PAGE|Academy admin|aria-label="Admin"|\/api|academy\/admin|forbidden|403/, `${JSON.stringify(roles)}: names nothing`)
  }
  const admin = await renderAdmin({ status: 'authenticated', user: person(['admin']) })
  assert.match(admin, /<nav class="ws-admin-nav" aria-label="Admin"><p class="ws-info">Academy admin<\/p><a aria-current="page" class="active" href="\/admin\/academy\/events"[^>]*>Events<\/a><a class="" href="\/admin\/identities"[^>]*>Identities<\/a><\/nav><p>ADMIN PAGE<\/p>/)
})

test('/account links the console only for the admin role, and names no role', async () => {
  const { default: Account } = await load('/src/pages/app/Account.jsx')
  const page = roles => renderWithSession({ status: 'authenticated', user: person(roles) }, '/account',
    [createElement(Route, { key: 'a', path: '/account', element: createElement(Account) })])
  const admin = await page(['admin'])
  assert.match(admin, /<a class="ws-text-link" href="\/admin"[^>]*><span>Academy admin/)
  assert.doesNotMatch(text(admin), /\broles?\b|\badmin\b(?! →)/i, 'the link text only')
  for (const roles of [[], ['staff'], ['mentor']]) assert.doesNotMatch(await page(roles), /Academy admin|href="\/admin"/, JSON.stringify(roles))
})

test('admin paths stay in the application shell: an unknown one is not the public NotFound', async () => {
  const { default: App } = await load('/src/app/App.jsx')
  for (const path of ['/admin', '/admin/academy/events', '/admin/nothing-here']) {
    const html = renderToStaticMarkup(createElement(MemoryRouter, { initialEntries: [path] }, createElement(App)))
    assert.match(html, /<div class="ws-site ws-app">/, path)
    assert.match(html, /<section class="ws-section ws-auth" aria-busy="true"><p class="ws-info">Loading\.<\/p><\/section>/, `${path}: the console's own chunk is loading`)
    assert.doesNotMatch(html, /aria-label="Admin"|ADMIN/, `${path}: nothing of the console before its guard`)
    assert.doesNotMatch(html, /This page does not exist|ws-footer/, path)
  }
  const unknown = await renderAdmin({ status: 'authenticated', user: person(['admin']) }, '/admin/nothing-here')
  assert.match(unknown, /ADMIN PAGE/, 'the layout serves every /admin path')
  const { AdminNotFound } = await load('/src/pages/admin/AdminParts.jsx')
  assert.match(text(inRouter(createElement(AdminNotFound))), /Not found This admin page does not exist\. Academy events/)
})

test('a malformed event id is not found without asking the API', async () => {
  const { isEventId } = await rules()
  assert.equal(isEventId(EVENT.id), true)
  for (const value of ['', 'new', '123', `${EVENT.id}x`, '../events', undefined]) assert.equal(isEventId(value), false, String(value))
  const { default: AdminEventDetail } = await load('/src/pages/admin/AdminEventDetail.jsx')
  const { AdminEventEdit } = await load('/src/pages/admin/AdminEventForm.jsx')
  for (const [element, path] of [[AdminEventDetail, '/admin/academy/events/:eventId'], [AdminEventEdit, '/admin/academy/events/:eventId/edit']]) {
    const html = renderToStaticMarkup(createElement(MemoryRouter, { initialEntries: [path.replace(':eventId', 'not-a-uuid')] },
      createElement(Routes, null, createElement(Route, { path, element: createElement(element) }))))
    assert.match(text(html), /Not found This event does not exist\./)
    assert.doesNotMatch(html, /aria-busy/, 'no read was started')
  }
})

test('the timezone choices always include Asia/Kolkata and UTC, keep aliases apart and never rewrite a stored zone', async () => {
  const { timezoneOptions, emptyForm, formFromEvent, updateBody } = await rules()
  // (a) a runtime list without Asia/Kolkata, as Node 22's ICU returns.
  const node22 = ['Asia/Calcutta', 'Europe/Kiev', 'Europe/London']
  assert.deepEqual(timezoneOptions({ supported: node22 }), ['Asia/Calcutta', 'Asia/Kolkata', 'Europe/Kiev', 'Europe/London', 'UTC'])
  assert.equal(emptyForm().timezone, 'Asia/Kolkata')
  // (b) both alias forms are two choices: nothing is mapped.
  assert.deepEqual(timezoneOptions({ supported: ['Europe/Kyiv', 'Europe/Kiev', 'Asia/Kolkata'] }), ['Asia/Kolkata', 'Europe/Kiev', 'Europe/Kyiv', 'UTC'])
  // (c) a stored zone missing from the list is offered verbatim, and not sent back.
  const stored = { ...EVENT, timezone: 'Asia/Calcutta' }
  assert.ok(timezoneOptions({ stored: 'Asia/Calcutta', supported: ['Europe/London'] }).includes('Asia/Calcutta'))
  assert.deepEqual(updateBody(stored, formFromEvent(stored)), {})
  assert.deepEqual(updateBody(stored, { ...formFromEvent(stored), title: 'Renamed' }), { title: 'Renamed' })
  // (d) no Intl.supportedValuesOf: the required set plus the stored value.
  const original = Intl.supportedValuesOf
  try {
    Intl.supportedValuesOf = undefined
    assert.deepEqual(timezoneOptions({ stored: 'America/New_York' }), ['America/New_York', 'Asia/Kolkata', 'UTC'])
    assert.deepEqual(timezoneOptions(), ['Asia/Kolkata', 'UTC'])
  } finally {
    Intl.supportedValuesOf = original
  }
})

test('create sends every B-1 field, trimmed, and never the registration window', async () => {
  const { createBody, emptyForm } = await rules()
  const body = createBody({
    ...emptyForm(), slug: ' market-structure ', title: '  Market structure ', summary: '   ', description: ' Two parts. ',
    event_type: 'workshop', delivery_mode: 'online', capacity: ' 30 ', covered: true,
  })
  assert.deepEqual(body, {
    slug: 'market-structure', title: 'Market structure', summary: null, description: 'Two parts.', event_type: 'workshop',
    delivery_mode: 'online', timezone: 'Asia/Kolkata', capacity: 30, waitlist_enabled: false, participation_policy: 'academy_participation',
  })
  assert.equal(createBody({ ...emptyForm(), delivery_mode: 'online' }).capacity, null, 'empty capacity is unlimited')
  assert.equal(createBody({ ...emptyForm(), delivery_mode: 'physical', covered: true }).participation_policy, null, 'never covered unless online')
  assert.ok(!('registration_opens_at' in body) && !('registration_closes_at' in body))
})

test('edit sends only what changed; a published event never sends its slug or timezone', async () => {
  const { formFromEvent, updateBody } = await rules()
  assert.deepEqual(updateBody(EVENT, formFromEvent(EVENT)), {}, 'untouched: nothing to send')
  assert.deepEqual(updateBody(EVENT, { ...formFromEvent(EVENT), capacity: '', waitlist_enabled: true }), { capacity: null, waitlist_enabled: true })
  assert.deepEqual(updateBody(EVENT, { ...formFromEvent(EVENT), covered: false }), { participation_policy: null })
  // Leaving ONLINE clears coverage in the same edit (update_event's rule).
  assert.deepEqual(updateBody(EVENT, { ...formFromEvent(EVENT), delivery_mode: 'hybrid' }), { delivery_mode: 'hybrid', participation_policy: null })
  const published = { ...EVENT, status: 'published' }
  assert.deepEqual(updateBody(published, { ...formFromEvent(published), slug: 'other', timezone: 'UTC', title: 'New title' }), { title: 'New title' })
  assert.deepEqual(updateBody({ ...EVENT, summary: '' }, formFromEvent({ ...EVENT, summary: '' })), {}, 'an empty stored text is not rewritten as null')
  const body = updateBody(EVENT, { ...formFromEvent(EVENT), title: 'x' })
  assert.ok(!('registration_opens_at' in body) && !('registration_closes_at' in body))
})

test('client checks mirror the schema, and skip fields fixed by the status', async () => {
  const { emptyForm, validateForm } = await rules()
  const valid = { ...emptyForm(), slug: 'a-b-1', title: 'T', event_type: 'workshop', delivery_mode: 'online' }
  assert.deepEqual(validateForm(valid), {})
  assert.deepEqual(Object.keys(validateForm(emptyForm())).sort(), ['delivery_mode', 'event_type', 'slug', 'title'])
  for (const slug of ['A-b', 'a--b', '-a', 'a b', 'a_b', 'a-']) assert.ok(validateForm({ ...valid, slug }).slug, slug)
  assert.ok(validateForm({ ...valid, slug: 'a'.repeat(201) }).slug)
  assert.ok(validateForm({ ...valid, title: 't'.repeat(201) }).title)
  assert.ok(validateForm({ ...valid, summary: 's'.repeat(501) }).summary)
  assert.ok(validateForm({ ...valid, description: 'd'.repeat(20001) }).description)
  for (const capacity of ['0', '-1', '1.5', 'ten', '2147483648']) assert.ok(validateForm({ ...valid, capacity }).capacity, capacity)
  for (const capacity of ['', '1', ' 25 ']) assert.equal(validateForm({ ...valid, capacity }).capacity, undefined, capacity)
  assert.ok(validateForm({ ...valid, delivery_mode: 'physical', covered: true }).participation_policy)
  assert.deepEqual(validateForm({ ...valid, slug: 'Legacy_Slug', timezone: '' }, { fixed: ['slug', 'timezone'] }), {})
})

test('refusals are read by status and code only', async () => {
  const { adminFailure, SAVE_MESSAGES } = await rules()
  const cases = [
    [{ status: 401, code: 'authentication_required' }, 'session-ended'],
    [{ status: 401, code: '' }, 'failed'],
    [{ status: 403, code: 'forbidden' }, 'forbidden'],
    [{ status: 403, code: 'request_origin_rejected' }, 'origin-rejected'],
    [{ status: 404, code: 'academy_event_not_found' }, 'not-found'],
    [{ status: 409, code: 'academy_duplicate_slug' }, 'duplicate-slug'],
    [{ status: 409, code: 'academy_event_not_editable' }, 'not-editable'],
    [{ status: 409, code: 'academy_conflict' }, 'failed'],
    [{ status: 422, code: 'academy_invalid_event_settings' }, 'invalid-settings'],
    [{ status: 422, code: '', fields: { slug: 'String should match pattern' } }, 'fields'],
    [{ status: 422, code: '', fields: {} }, 'failed'],
    [{ status: 0 }, 'unreachable'],
    [{ status: 500, code: '' }, 'unreachable'],
    [{ status: 503, code: 'academy_registration_unavailable' }, 'unreachable'],
  ]
  for (const [error, kind] of cases) assert.equal(adminFailure({ ...error, message: 'forbidden duplicate not editable' }), kind, JSON.stringify(error))
  for (const kind of ['origin-rejected', 'duplicate-slug', 'not-editable', 'invalid-settings', 'fields', 'unreachable', 'failed']) assert.ok(SAVE_MESSAGES[kind], kind)
  assert.match(SAVE_MESSAGES['origin-rejected'], /Nothing was saved/)
  assert.match(SAVE_MESSAGES.unreachable, /may not have been saved/, 'an unanswered write is not claimed either way')
})

test('the event form: labelled controls, Asia/Kolkata by default, coverage only for online events', async () => {
  const { EventForm } = await load('/src/pages/admin/AdminEventForm.jsx')
  const create = inRouter(createElement(EventForm, { onSaved: () => {}, supportedZones: ['Asia/Calcutta', 'Europe/London'] }))
  for (const name of ['Title', 'Slug', 'Summary', 'Description', 'Event type', 'Delivery', 'Timezone', 'Capacity']) {
    const label = create.match(new RegExp(`<label for="([^"]+)">${name}</label>`))
    assert.ok(label, `${name} is labelled`)
    assert.match(create, new RegExp(`<(input|select|textarea) id="${label[1]}"`), name)
  }
  assert.match(create, /<option value="Asia\/Kolkata" selected="">Asia\/Kolkata<\/option>/, 'the default even when the runtime lacks it')
  assert.match(create, /<option value="Asia\/Calcutta">/)
  assert.match(create, /<input id="[^"]+" type="checkbox" disabled="" name="participation_policy"/, 'no mode chosen yet: coverage is disabled')
  assert.match(text(create), /Coverage is available for online events only\. Coverage alone does not open registration/)
  assert.match(text(create), /Each participant acknowledges the policy themselves/)
  assert.doesNotMatch(text(create), /on (their|the participant’s) behalf|register (them|participants)|acknowledge for/i)
  for (const name of ['registration_opens_at', 'registration_closes_at']) {
    const input = create.match(new RegExp(`<input[^>]*name="${name}"[^>]*>`))[0]
    assert.match(input, /type="datetime-local"/, name)
    assert.doesNotMatch(input, /disabled/, name)
  }
  assert.match(text(create), /Registration opens Time in Asia\/Kolkata/, 'the zone is named beside the field')
  assert.match(create, /<button type="submit" class="ws-button" aria-busy="false">Create draft event<\/button>/)
  assert.doesNotMatch(create, /aria-invalid|ws-form-error/, 'no error before an attempt')

  const covered = inRouter(createElement(EventForm, { event: EVENT, onSaved: () => {}, supportedZones: [] }))
  const coverage = covered.match(/<input[^>]*name="participation_policy"[^>]*>/)[0]
  assert.match(coverage, /checked=""/)
  assert.doesNotMatch(coverage, /disabled/)
  assert.match(covered, /<button type="submit" class="ws-button" aria-busy="false">Save changes<\/button>/)
  assert.doesNotMatch(covered, /disabled/, 'a draft keeps every field editable')

  const published = inRouter(createElement(EventForm, { event: { ...EVENT, status: 'published', timezone: 'Asia/Calcutta' }, onSaved: () => {}, supportedZones: [] }))
  assert.match(published.match(/<input[^>]*name="slug"[^>]*>/)[0], /disabled=""/, 'slug read-only')
  assert.match(published.match(/<select[^>]*name="timezone"[^>]*>/)[0], /disabled=""/, 'timezone read-only')
  assert.match(published, /<option value="Asia\/Calcutta" selected="">/, 'the stored zone, verbatim')
  assert.match(text(published), /A published event keeps its slug\..*A published event keeps its timezone\./)
})

test('admin loading states are busy without live-region chatter', async () => {
  const { AdminLoading } = await load('/src/pages/admin/AdminParts.jsx')
  const html = renderToStaticMarkup(createElement(AdminLoading, { what: 'events' }))
  assert.match(html, /aria-busy="true"/)
  assert.doesNotMatch(html, /aria-live/)
})

test('the event facts: every field read-only, the null window stated as the rule, Edit only while editable', async () => {
  const { EventFacts } = await load('/src/pages/admin/AdminEventDetail.jsx')
  const facts = event => inRouter(createElement(EventFacts, { event }))
  const draft = text(facts(EVENT))
  for (const fact of ['Status Draft', 'Slug market-structure', 'Type Workshop', 'Delivery Online', 'Timezone Asia/Kolkata', 'Capacity 20 places',
    'Waitlist Not offered', 'Coverage Covered by the Academy participation policy', 'Registration opens At publication',
    'Registration closes When the first session starts', 'Created Sun 11 Oct 2026, 11:30 GMT+5:30']) {
    assert.ok(draft.includes(fact), fact)
  }
  assert.match(facts(EVENT), /href="\/admin\/academy\/events\/0b6f3c1e-7d2a-4f7e-9a51-2c3d4e5f6a7b\/edit"[^>]*>Edit event/)
  const cancelled = facts({ ...EVENT, status: 'cancelled', cancelled_at: '2026-10-12T00:00:00', cancellation_reason: 'Venue unavailable', capacity: null })
  assert.doesNotMatch(cancelled, /Edit event/)
  assert.match(text(cancelled), /Capacity Unlimited.*Cancellation reason Venue unavailable/)
  assert.doesNotMatch(draft, /created_by|updated_by|\ba\b Last/, 'no actor ids')
  for (const html of [facts(EVENT), cancelled]) {
    assert.doesNotMatch(html, /Publish|Cancel event|Complete|Sessions|Registrations|Roster|Attendance|Resources/, 'no B-2/B-3 actions')
  }
})
