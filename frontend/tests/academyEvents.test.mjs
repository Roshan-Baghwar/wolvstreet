import assert from 'node:assert/strict'
import { afterEach, test } from 'node:test'
import { getParticipationPolicy, getPublicEvent, listPublicEvents, parseInstant, upcomingEvents } from '../src/api/academy.js'
import { instantLabel, needsPolicy, paragraphs, registrationState, timezoneLabel } from '../src/components/academy/eventDetail.js'
import { availabilityLabel, deliveryLabel, eventTypeLabel, eventWhen, registrationAvailability } from '../src/components/home/eventFormat.js'

// Shaped like the backend's PublicEventSummary (app/schemas/academy.py).
const event = (overrides = {}) => ({
  id: 'e1', slug: 'risk-fundamentals', title: 'Risk Management Fundamentals', summary: null,
  event_type: 'open_session', status: 'published', delivery_mode: 'online', timezone: 'Asia/Kolkata',
  starts_at: '2026-10-10T13:00:00', ends_at: '2026-10-10T14:30:00',
  registration_opens_at: null, registration_closes_at: null, registration_open: true, capacity_state: 'available',
  participation_policy: 'academy_participation', published_at: '2026-09-01T00:00:00', cancelled_at: null, cancellation_reason: null, completed_at: null,
  ...overrides,
})

const realFetch = globalThis.fetch
afterEach(() => { globalThis.fetch = realFetch })

test('events come from the public Academy API through the one client', async () => {
  let seen
  globalThis.fetch = async (url, init) => { seen = { url, init }; return Response.json([]) }
  const controller = new AbortController()
  assert.deepEqual(await listPublicEvents({ signal: controller.signal }), [])
  assert.equal(seen.url, '/api/v1/academy/events?status=published')
  assert.equal(seen.init.signal, controller.signal)
})

test('naive backend instants are read as UTC', () => {
  assert.equal(parseInstant('2026-10-10T13:00:00').toISOString(), '2026-10-10T13:00:00.000Z')
  assert.equal(parseInstant('2026-10-10T13:00:00+05:30').toISOString(), '2026-10-10T07:30:00.000Z')
  assert.equal(parseInstant(null), null)
  assert.equal(parseInstant('not a date'), null)
})

test('upcoming means published, scheduled and not yet ended, soonest first', () => {
  const now = new Date('2026-10-01T00:00:00Z')
  const events = [
    event({ id: 'later', starts_at: '2026-11-01T10:00:00', ends_at: '2026-11-01T11:00:00' }),
    event({ id: 'past', starts_at: '2026-09-20T10:00:00', ends_at: '2026-09-20T11:00:00' }),
    event({ id: 'running', starts_at: '2026-09-30T20:00:00', ends_at: '2026-10-01T02:00:00' }),
    event({ id: 'unscheduled', starts_at: null, ends_at: null }),
    event({ id: 'cancelled', status: 'cancelled' }),
    event({ id: 'soon' }),
  ]
  assert.deepEqual(upcomingEvents(events, { now }).map(e => e.id), ['running', 'soon', 'later'])
  assert.deepEqual(upcomingEvents(events, { now, limit: 1 }).map(e => e.id), ['running'])
  assert.deepEqual(upcomingEvents([], { now }), [])
  assert.throws(() => upcomingEvents({ detail: 'x' }), TypeError, 'an unexpected payload is an error, not an empty list')
})

test('dates and times are stated in the event timezone, with the zone named', () => {
  assert.deepEqual(eventWhen(event()), {
    weekday: 'Sat', day: '10', month: 'Oct', date: 'Sat 10 Oct 2026', time: '18:30–20:00 GMT+5:30', iso: '2026-10-10T13:00:00.000Z',
  })
  const bootcamp = eventWhen(event({ timezone: 'UTC', starts_at: '2026-10-10T09:00:00', ends_at: '2026-10-11T17:00:00' }))
  assert.equal(bootcamp.date, '10–11 Oct 2026')
  assert.equal(bootcamp.time, 'Starts 09:00 UTC')
  assert.equal(eventWhen(event({ timezone: 'UTC', starts_at: '2026-10-30T09:00:00', ends_at: '2026-11-02T17:00:00' })).date, '30 Oct – 2 Nov 2026')
  assert.equal(eventWhen(event({ timezone: 'Not/AZone' })).time, '13:00–14:30 UTC', 'an unknown zone falls back to UTC, still named')
  assert.equal(eventWhen(event({ starts_at: null })), null)
})

test('registration state is plain words, never a countdown or seat count', () => {
  const now = new Date('2026-10-01T00:00:00Z')
  assert.equal(availabilityLabel(event(), { now }), 'Places available')
  assert.equal(availabilityLabel(event({ capacity_state: 'unlimited' }), { now }), 'Places available')
  assert.equal(availabilityLabel(event({ capacity_state: 'waitlist' }), { now }), 'Full — waitlist open')
  assert.equal(availabilityLabel(event({ capacity_state: 'full' }), { now }), 'Full')
  assert.equal(availabilityLabel(event({ registration_open: false, registration_closes_at: '2026-09-30T00:00:00' }), { now }), 'Registration closed')
  assert.equal(availabilityLabel(event({ registration_open: false }), { now }), 'Registration not yet open')
  assert.equal(availabilityLabel(event({ registration_open: false, participation_policy: null }), { now }), 'Registration not available')
  const early = event({ registration_open: false, registration_opens_at: '2026-10-05T04:00:00' })
  assert.equal(availabilityLabel(early, { now }), 'Registration not yet open', 'the listing does not ask for the policy, so names no date')
  assert.equal(availabilityLabel(early, { now, policy: 'published' }), 'Registration opens 5 Oct')
})

// Issue #106 F1 (Slice D-a): since OQ-4 Slice C, registration_open is false
// for unnamed reasons, so "closed" needs the window to have ended and a date
// needs a covered event and a published policy.
test('availability says closed only after the window, and a date only when it can open then', () => {
  const now = new Date('2026-10-01T00:00:00Z')
  const kind = (overrides, policy) => registrationAvailability(event(overrides), { now, policy }).kind
  const closedWindow = { registration_open: false, registration_closes_at: '2026-09-30T00:00:00' }
  const future = { registration_open: false, registration_opens_at: '2026-10-05T04:00:00' }
  // F1-1, F1-2, F1-3: unchanged.
  assert.equal(kind({ status: 'cancelled', registration_open: false }), 'cancelled')
  assert.equal(kind({ status: 'completed', registration_open: false }), 'past')
  assert.equal(kind({ starts_at: '2026-09-20T10:00:00', ends_at: '2026-09-20T11:00:00' }), 'past')
  assert.deepEqual(['available', 'unlimited', 'waitlist', 'full'].map(capacity_state => kind({ capacity_state })), ['open', 'open', 'waitlist', 'full'])
  // F1-4: closed only once the window has ended (registration_closes_at, else the first session's start).
  assert.equal(kind(closedWindow), 'closed')
  assert.equal(kind({ ...closedWindow, participation_policy: null }), 'closed', 'an ended window is closed, covered or not')
  assert.equal(kind({ registration_open: false, starts_at: '2026-09-30T12:00:00', ends_at: '2026-10-02T12:00:00' }), 'closed', 'the default window ends when the first session starts')
  assert.equal(kind({ registration_open: false }, 'unpublished'), 'pending', 'the production default (no published version) is never "closed" before the window ends')
  // F1-5: uncovered is "not available", never promised a date, whatever the policy.
  for (const policy of ['published', 'unpublished', 'unknown']) {
    assert.equal(kind({ ...future, participation_policy: null }, policy), 'unavailable', policy)
    assert.equal(kind({ registration_open: false, participation_policy: undefined }, policy), 'unavailable', policy)
  }
  // F1-6: a date only for a covered event with a published policy.
  assert.equal(kind(future, 'published'), 'upcoming')
  // F1-7: otherwise neutral, with no date.
  assert.equal(kind(future, 'unpublished'), 'pending')
  assert.equal(kind(future, 'unknown'), 'pending')
  assert.equal(kind(future), 'pending')
  assert.equal(kind({ registration_open: false, starts_at: null, ends_at: null }), 'pending', 'an unscheduled event is not called closed')
  assert.equal(kind({ registration_open: false, registration_opens_at: '2026-09-01T00:00:00' }, 'published'), 'pending', 'a past opening date is never shown')
})

test('the event page asks for the policy only when the answer can change what it shows', () => {
  const now = new Date('2026-10-01T00:00:00Z')
  const future = { registration_open: false, registration_opens_at: '2026-10-05T04:00:00' }
  assert.equal(needsPolicy(event(future), now), true)
  assert.equal(needsPolicy(event(), now), false, 'already open')
  assert.equal(needsPolicy(event({ ...future, participation_policy: null }), now), false, 'uncovered: never a date')
  assert.equal(needsPolicy(event({ registration_open: false }), now), false, 'no opening date')
  assert.equal(needsPolicy(event({ registration_open: false, registration_opens_at: '2026-09-01T00:00:00' }), now), false, 'opening date passed')
  assert.equal(needsPolicy(event({ ...future, status: 'cancelled' }), now), false)
  assert.equal(needsPolicy(null, now), false)
})

test('policy discovery is one uncached request to the public endpoint', async () => {
  let seen
  globalThis.fetch = async (url, init) => { seen = { url, init }; return Response.json({ policy: 'academy_participation', version: 'v1' }) }
  assert.deepEqual(await getParticipationPolicy(), { policy: 'academy_participation', version: 'v1' })
  assert.equal(seen.url, '/api/v1/academy/participation-policy')
  assert.equal(seen.init.cache, 'no-store')
  globalThis.fetch = async () => Response.json({ detail: { code: 'academy_registration_unavailable', message: 'Academy registration is not available yet.' } }, { status: 503 })
  await assert.rejects(getParticipationPolicy(), { name: 'ApiError', status: 503, code: 'academy_registration_unavailable' })
})

test('event types and delivery use the Academy vocabulary', () => {
  assert.deepEqual(['open_session', 'workshop', 'weekend_bootcamp', 'intensive_bootcamp', 'other_programme', 'unknown'].map(eventTypeLabel),
    ['Open session', 'Workshop', 'Weekend bootcamp', 'Intensive bootcamp', 'Academy event', 'Academy event'])
  assert.deepEqual(['online', 'physical', 'hybrid'].map(deliveryLabel), ['Online', 'In person', 'Online and in person'])
})

test('one event is read by slug from the public Academy API', async () => {
  let seen
  globalThis.fetch = async url => { seen = url; return Response.json({ id: 'e1' }) }
  assert.deepEqual(await getPublicEvent('risk fundamentals/2'), { id: 'e1' })
  assert.equal(seen, '/api/v1/academy/events/risk%20fundamentals%2F2')
  globalThis.fetch = async () => Response.json({ detail: { code: 'academy_event_not_found', message: 'Academy event not found.' } }, { status: 404 })
  await assert.rejects(getPublicEvent('missing'), { name: 'ApiError', status: 404, message: 'Academy event not found.' })
})

test('the event page names the zone and its offset at the event, never the visitor’s clock', () => {
  assert.equal(timezoneLabel('Asia/Kolkata', new Date('2026-10-10T13:00:00Z')), 'Asia/Kolkata · GMT+5:30')
  assert.equal(timezoneLabel('Europe/London', new Date('2026-07-01T12:00:00Z')), 'Europe/London · BST')
  assert.equal(timezoneLabel('Europe/London', new Date('2026-12-01T12:00:00Z')), 'Europe/London · GMT')
  assert.equal(timezoneLabel('America/New_York', new Date('2026-12-01T12:00:00Z')), 'America/New York · GMT-5')
  assert.equal(timezoneLabel('UTC'), 'UTC')
  assert.equal(timezoneLabel('Not/AZone'), 'UTC', 'an unknown zone falls back to UTC, still named')
  assert.equal(instantLabel('2026-10-05T04:00:00', 'Asia/Kolkata'), 'Mon 5 Oct 2026, 09:30 GMT+5:30')
  assert.equal(instantLabel(null, 'Asia/Kolkata'), '')
})

test('registration state comes only from status, registration_open and capacity_state', () => {
  const now = new Date('2026-10-01T00:00:00Z')
  const state = overrides => registrationState(event(overrides), { now })
  assert.deepEqual(state(), { kind: 'open', label: 'Places available', note: 'Registration is free.', action: 'Register' })
  assert.equal(state({ capacity_state: 'unlimited' }).action, 'Register')
  assert.deepEqual([state({ capacity_state: 'waitlist' }).label, state({ capacity_state: 'waitlist' }).action], ['Full — waitlist open', 'Join waitlist'])
  assert.deepEqual([state({ capacity_state: 'full' }).label, state({ capacity_state: 'full' }).action], ['Full', undefined])
  const future = { registration_open: false, registration_opens_at: '2026-10-05T04:00:00' }
  const early = registrationState(event(future), { now, policy: 'published' })
  assert.deepEqual([early.kind, early.note, early.action], ['upcoming', 'Registration opens Mon 5 Oct 2026, 09:30 GMT+5:30.', undefined])
  assert.deepEqual(state(future), { kind: 'pending', label: 'Registration not yet open', note: 'Registration for this event has not opened.' })
  assert.deepEqual(state({ ...future, participation_policy: null }), { kind: 'unavailable', label: 'Registration not available', note: 'Registration is not open for this event.' })
  const closed = state({ registration_open: false, registration_closes_at: '2026-09-30T00:00:00' })
  assert.deepEqual(closed, { kind: 'closed', label: 'Registration closed', note: 'This event is no longer taking registrations.' })
  for (const overrides of [{ registration_open: false }, { ...future, participation_policy: null }]) {
    assert.doesNotMatch(JSON.stringify(state(overrides)), /no longer|opens/, 'never "closed" before the window ends, never a date it cannot keep')
  }
  assert.deepEqual(state({ status: 'cancelled', cancellation_reason: 'Speaker unavailable.' }), { kind: 'cancelled', label: 'Cancelled', note: 'Speaker unavailable.' })
  assert.equal(state({ status: 'cancelled' }).note, 'This event has been cancelled.')
  assert.equal(state({ status: 'completed' }).kind, 'past')
  assert.equal(state({ starts_at: '2026-09-20T10:00:00', ends_at: '2026-09-20T11:00:00' }).kind, 'past', 'an ended event cannot be registered for')
  for (const overrides of [{}, { capacity_state: 'waitlist' }]) {
    assert.doesNotMatch(JSON.stringify(state(overrides)), /\d+ (places|seats|left)|hurry|only/i, 'never a count or pressure')
  }
})

test('descriptions keep their paragraphs', () => {
  assert.deepEqual(paragraphs('One.\n\nTwo,\nstill two.\n \n\nThree.'), ['One.', 'Two,\nstill two.', 'Three.'])
  assert.deepEqual(paragraphs(null), [])
})
