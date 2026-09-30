import assert from 'node:assert/strict'
import { afterEach, test } from 'node:test'
import { listPublicEvents, parseInstant, upcomingEvents } from '../src/api/academy.js'
import { availabilityLabel, deliveryLabel, eventTypeLabel, eventWhen } from '../src/components/home/eventFormat.js'

// Shaped like the backend's PublicEventSummary (app/schemas/academy.py).
const event = (overrides = {}) => ({
  id: 'e1', slug: 'risk-fundamentals', title: 'Risk Management Fundamentals', summary: null,
  event_type: 'open_session', status: 'published', delivery_mode: 'online', timezone: 'Asia/Kolkata',
  starts_at: '2026-10-10T13:00:00', ends_at: '2026-10-10T14:30:00',
  registration_opens_at: null, registration_closes_at: null, registration_open: true, capacity_state: 'available',
  published_at: '2026-09-01T00:00:00', cancelled_at: null, cancellation_reason: null, completed_at: null,
  ...overrides,
})

const realFetch = globalThis.fetch
afterEach(() => { globalThis.fetch = realFetch })

test('events come from the public Academy API through the one client', async () => {
  let seen
  globalThis.fetch = async (url, init) => { seen = { url, init }; return Response.json([]) }
  const controller = new AbortController()
  assert.deepEqual(await listPublicEvents({ signal: controller.signal }), [])
  assert.equal(seen.url, 'http://localhost:8000/api/v1/academy/events?status=published')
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
  assert.equal(availabilityLabel(event({ registration_open: false }), { now }), 'Registration closed')
  assert.equal(availabilityLabel(event({ registration_open: false, registration_opens_at: '2026-10-05T04:00:00' }), { now }), 'Registration opens 5 Oct')
})

test('event types and delivery use the Academy vocabulary', () => {
  assert.deepEqual(['open_session', 'workshop', 'weekend_bootcamp', 'intensive_bootcamp', 'other_programme', 'unknown'].map(eventTypeLabel),
    ['Open session', 'Workshop', 'Weekend bootcamp', 'Intensive bootcamp', 'Academy event', 'Academy event'])
  assert.deepEqual(['online', 'physical', 'hybrid'].map(deliveryLabel), ['Online', 'In person', 'Online and in person'])
})
