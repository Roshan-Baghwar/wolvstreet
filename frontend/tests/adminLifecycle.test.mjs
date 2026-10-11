import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { createServer } from 'vite'

// Milestone B-2b (Issue #106): the Academy event lifecycle in the admin
// console. What is offered follows the event and the page's one sessions
// read, and never infers anything from a read that is loading or failed;
// the confirmations state the consequences without claiming registration
// opens. The browser suite (e2e/adminLifecycle.spec.js) drives the real API.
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

const rules = () => load('/src/components/admin/adminLifecycle.js')
const text = html => html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim()
const inRouter = element => renderToStaticMarkup(createElement(MemoryRouter, null, element))

const EVENT = Object.freeze({
  id: '0b6f3c1e-7d2a-4f7e-9a51-2c3d4e5f6a7b', slug: 'market-structure', title: 'Market structure', summary: null, description: null,
  event_type: 'workshop', status: 'draft', delivery_mode: 'online', capacity: null, waitlist_enabled: false,
  registration_opens_at: null, registration_closes_at: null, timezone: 'Asia/Kolkata', participation_policy: 'academy_participation',
  published_at: null, cancelled_at: null, completed_at: null, cancellation_reason: null,
  created_by_id: 'a', updated_by_id: 'a', created_at: '2026-10-11T06:00:00', updated_at: '2026-10-11T06:00:00',
})
const session = status => ({ id: `s-${status}`, status })
const ready = list => ({ status: 'ready', data: list })

test('what is offered follows the status and a loaded sessions read; loading or failed infers nothing', async () => {
  const { lifecycleActions } = await rules()
  for (const status of ['cancelled', 'completed']) {
    for (const sessions of [ready([]), ready([session('scheduled')]), { status: 'loading', data: null }, { status: 'error', data: null }]) {
      assert.deepEqual(lifecycleActions({ ...EVENT, status }, sessions), { kind: 'read-only' }, `${status}/${sessions.status}`)
    }
  }
  for (const status of ['draft', 'published']) {
    const event = { ...EVENT, status }
    assert.deepEqual(lifecycleActions(event, { status: 'loading', data: null }), { kind: 'checking' })
    for (const failed of ['error', 'not-found']) {
      assert.deepEqual(lifecycleActions(event, { status: failed, data: null }), { kind: 'sessions-error' }, 'a failed read is not zero sessions')
    }
    assert.deepEqual(lifecycleActions(event, { status: 'ready', data: null }), { kind: 'sessions-error' })
  }
  assert.deepEqual(lifecycleActions(EVENT, ready([])).publish, { enabled: false, reason: 'Add at least one scheduled session to publish.' })
  assert.deepEqual(lifecycleActions(EVENT, ready([session('cancelled'), session('completed')])).publish.enabled, false)
  assert.deepEqual(lifecycleActions(EVENT, ready([session('cancelled'), session('scheduled')])).publish, { enabled: true, reason: null })
  const published = { ...EVENT, status: 'published' }
  assert.deepEqual(lifecycleActions(published, ready([session('scheduled'), session('scheduled'), session('completed')])), {
    kind: 'published', scheduled: 2, cancel: { enabled: true, reason: null },
    complete: { enabled: false, reason: 'Complete or cancel its scheduled sessions first.' },
  })
  assert.deepEqual(lifecycleActions(published, ready([session('completed'), session('cancelled')])).complete, { enabled: true, reason: null })
  assert.deepEqual(lifecycleActions(published, ready([])).complete, { enabled: true, reason: null }, 'the server decides an empty event')
})

test('the publish checklist states the prerequisites and never claims registration opens', async () => {
  const { publishChecklist, PUBLISH_STATEMENT, unknownZoneWarning } = await rules()
  const answers = event => Object.fromEntries(publishChecklist(event, 'unavailable'))
  for (const covered of [true, false]) {
    for (const mode of ['online', 'physical', 'hybrid']) {
      for (const policy of ['ready', 'unavailable', 'error', 'loading', 'idle']) {
        const event = { ...EVENT, delivery_mode: mode, participation_policy: covered ? 'academy_participation' : null }
        const items = Object.fromEntries(publishChecklist(event, policy))
        assert.equal(items['Covered by the participation policy'], covered ? 'Yes' : 'No')
        assert.equal(items['Delivered online'], mode === 'online' ? 'Yes' : 'No')
        assert.equal(items['A participation-policy version is published'],
          { ready: 'Yes, at the moment', unavailable: 'No', loading: 'Checking…' }[policy] ?? 'Couldn’t be checked', policy)
        const all = `${Object.values(items).join(' ')} ${PUBLISH_STATEMENT}`
        assert.doesNotMatch(all, /registration (will|is) open|registration opens (now|on)|open for registration/i, `${covered}/${mode}/${policy}`)
      }
    }
  }
  assert.equal(answers(EVENT)['Registration window'], 'Opens at publication; closes when the first session starts')
  assert.equal(answers({ ...EVENT, registration_opens_at: '2026-11-10T03:30:00', registration_closes_at: '2026-11-17T15:30:00' })['Registration window'],
    'Opens Tue 10 Nov 2026, 09:00 GMT+5:30; closes Tue 17 Nov 2026, 21:00 GMT+5:30')
  assert.equal(answers({ ...EVENT, timezone: 'Mars/Base', registration_closes_at: '2026-11-17T15:30:00' })['Registration window'],
    'Opens at publication; closes Tue 17 Nov 2026, 15:30 UTC', 'labelled UTC, never the unknown zone')
  assert.equal(PUBLISH_STATEMENT, 'Publishing makes the event public. It does not by itself open registration, and it does not publish or change the participation policy. The policy state above can change independently.')
  assert.equal(unknownZoneWarning(EVENT), null)
  assert.equal(unknownZoneWarning({ ...EVENT, timezone: 'Mars/Base' }), 'Its timezone, Mars/Base, isn’t one this browser knows: the public page will show its times in UTC.')
})

test('cancel and complete consequences, and the done lines', async () => {
  const { cancelConsequences, COMPLETE_CONSEQUENCES, LIFECYCLE_DONE } = await rules()
  assert.deepEqual(cancelConsequences(2), [
    'This can’t be undone.',
    'Its 2 scheduled sessions are cancelled with the same reason. Completed sessions keep their status.',
    'The reason is shown publicly on the event page.',
    'Registrations are not changed, and participants are not notified automatically.',
  ])
  assert.equal(cancelConsequences(1)[1], 'Its 1 scheduled session is cancelled with the same reason. Completed sessions keep their status.')
  assert.equal(cancelConsequences(0)[1], 'It has no scheduled session to cancel.')
  assert.deepEqual(COMPLETE_CONSEQUENCES, ['This can’t be undone.', 'The public page will show the event as having taken place.', 'Participants are not notified.'])
  assert.match(LIFECYCLE_DONE.cancelled, /registrations are unchanged/)
})

test('lifecycle refusals by status and code: a reload for state changes and lost answers, the reason kept for a field error', async () => {
  const { adminFailure } = await load('/src/components/admin/adminEvents.js')
  const { lifecycleRefusal } = await rules()
  const refusal = (error, action = 'publish') => lifecycleRefusal(adminFailure({ message: 'x', ...error }), action)
  assert.deepEqual(refusal({ status: 409, code: 'academy_event_not_publishable' }),
    { message: 'This event has no scheduled session any more, so it can’t be published. Nothing was changed.', reload: true })
  assert.deepEqual(refusal({ status: 409, code: 'academy_invalid_event_transition' }, 'complete'),
    { message: 'This event’s state has changed since the page loaded. Nothing was changed.', reload: true })
  assert.equal(refusal({ status: 422, code: 'academy_invalid_cancellation' }, 'cancel').field, true)
  assert.equal(refusal({ status: 422, code: '', fields: { reason: 'String should have at least 1 character' } }, 'cancel').field, true)
  for (const [status, action, verb] of [[0, 'publish', 'published'], [502, 'cancel', 'cancelled'], [500, 'complete', 'completed']]) {
    assert.deepEqual(refusal({ status, code: '' }, action), { message: `The outcome is unknown: the event may or may not have been ${verb}. Reload to check.`, reload: true })
  }
  assert.match(refusal({ status: 403, code: 'request_origin_rejected' }).message, /Nothing was changed/)
})

test('the actions render by state: disabled with the reason, and nothing to do while loading or after a failed read', async () => {
  const { default: EventLifecycle } = await load('/src/pages/admin/AdminLifecycle.jsx')
  const render = (event, sessions) => inRouter(createElement(EventLifecycle, { event, sessions: { reload: () => {}, ...sessions }, onDone: () => {}, onReload: () => {} }))
  const draftEmpty = render(EVENT, ready([]))
  assert.match(draftEmpty, /<button type="button" class="ws-button" disabled="" aria-describedby="lifecycle-publish-reason">Publish event<\/button><p class="ws-field-hint" id="lifecycle-publish-reason">Add at least one scheduled session to publish\.<\/p>/)
  assert.doesNotMatch(render(EVENT, ready([session('scheduled')])), /disabled/)
  for (const status of ['loading', 'error']) {
    const html = render(EVENT, { status, data: null })
    assert.doesNotMatch(html, /<button[^>]*>(Publish event|Mark event completed|Cancel event)</, `${status}: no action`)
    assert.doesNotMatch(html, /Add at least one scheduled session/, `${status}: not read as zero sessions`)
  }
  assert.match(text(render(EVENT, { status: 'loading', data: null })), /Checking the event’s sessions…/)
  assert.match(text(render(EVENT, { status: 'error', data: null })), /The sessions couldn’t be loaded, so this event’s actions aren’t available\. Try again/)
  const published = text(render({ ...EVENT, status: 'published' }, ready([session('scheduled')])))
  assert.match(published, /Mark event completed Complete or cancel its scheduled sessions first\. Cancel event/)
  for (const status of ['cancelled', 'completed']) {
    const html = render({ ...EVENT, status }, ready([session('scheduled')]))
    assert.doesNotMatch(html, /<button/, status)
    assert.match(text(html), new RegExp(`This event is ${status} and read-only\\.`))
  }
})

test('the confirmations: publish keeps publication apart from registration; cancel says the reason is public and nothing else changes', async () => {
  const { LifecycleConfirm } = await load('/src/pages/admin/AdminLifecycle.jsx')
  const confirm = (kind, event = EVENT, scheduled = 1) => text(inRouter(createElement(LifecycleConfirm, { kind, event, scheduled, onClose: () => {}, onDone: () => {}, onReload: () => {} })))
  const publish = confirm('publish')
  assert.match(publish, /^Publish this event\? The event becomes public at \/academy\/events\/market-structure, with its sessions\. Its slug and timezone become fixed\. There is no unpublish\./)
  assert.match(publish, /Covered by the participation policy Yes Delivered online Yes A participation-policy version is published Checking… Registration window Opens at publication; closes when the first session starts/)
  assert.match(publish, /Publishing makes the event public\. It does not by itself open registration, and it does not publish or change the participation policy\./)
  assert.match(publish, /Publish event Keep as it is$/)
  assert.doesNotMatch(publish, /isn’t one this browser knows/)
  assert.match(confirm('publish', { ...EVENT, timezone: 'Mars/Base' }), /Its timezone, Mars\/Base, isn’t one this browser knows: the public page will show its times in UTC\./)
  const cancel = confirm('cancel', { ...EVENT, status: 'published' }, 3)
  assert.match(cancel, /^Cancel this event\? This can’t be undone\. Its 3 scheduled sessions are cancelled with the same reason\. Completed sessions keep their status\. The reason is shown publicly on the event page\. Registrations are not changed, and participants are not notified automatically\./)
  assert.match(cancel, /Reason Required, 1–500 characters\. It is shown publicly on the event page and with each session it cancels\./)
  assert.match(confirm('complete', { ...EVENT, status: 'published' }, 0), /^Mark this event completed\? This can’t be undone\. The public page will show the event as having taken place\. Participants are not notified\. Mark event completed Keep as it is$/)
})

test('the event page links its public page once published, and the facts show no lifecycle actions of their own', async () => {
  const { EventFacts } = await load('/src/pages/admin/AdminEventDetail.jsx')
  const facts = event => inRouter(createElement(EventFacts, { event }))
  assert.doesNotMatch(facts(EVENT), /View the public page/, 'a draft is not public')
  for (const status of ['published', 'cancelled', 'completed']) {
    assert.match(facts({ ...EVENT, status }), /href="\/academy\/events\/market-structure"[^>]*><span>View the public page/, status)
  }
  assert.match(text(facts(EVENT)), /Market structure/)
  assert.match(text(inRouter(createElement(EventFacts, { event: EVENT, notice: { text: 'Event published.', focus: 'event' } }))), /Event published\./)
  assert.doesNotMatch(text(inRouter(createElement(EventFacts, { event: EVENT, notice: { text: 'Session added.', focus: 'sessions' } }))), /Session added\./, 'a session notice belongs to the sessions')
})
