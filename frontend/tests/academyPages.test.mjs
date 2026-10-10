import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { createServer } from 'vite'

// The Academy overview and event pages, rendered through Vite's SSR loader
// like render.test.mjs. Data states are rendered from the page components
// directly, with payloads shaped like the backend's public schemas.
let server
let render
let routed

before(async () => {
  server = await createServer({
    root: fileURLToPath(new URL('..', import.meta.url)),
    cacheDir: fileURLToPath(new URL('../node_modules/.vite-test-academy', import.meta.url)),
    logLevel: 'error',
    server: { middlewareMode: true, ws: false },
    appType: 'custom',
    optimizeDeps: { noDiscovery: true, include: [] },
  })
  const { default: App } = await server.ssrLoadModule('/src/app/App.jsx')
  render = path => renderToStaticMarkup(createElement(MemoryRouter, { initialEntries: [path] }, createElement(App)))
  routed = node => renderToStaticMarkup(createElement(MemoryRouter, null, node))
})

after(() => server?.close())

const text = html => html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim()
const header = html => html.match(/<header class="ws-header">([\s\S]*?)<\/header>/)[1]
const main = html => html.match(/<main[^>]*>([\s\S]*?)<\/main>/)[1]

// PublicEventSummary + PublicEvent (backend app/schemas/academy.py).
const summary = (overrides = {}) => ({
  id: 'e1', slug: 'risk-fundamentals', title: 'Risk Management Fundamentals', summary: 'Position sizing and drawdown.',
  event_type: 'open_session', status: 'published', delivery_mode: 'online', timezone: 'Asia/Kolkata',
  starts_at: '2026-10-10T13:00:00', ends_at: '2026-10-10T14:30:00',
  registration_opens_at: null, registration_closes_at: null, registration_open: true, capacity_state: 'available',
  participation_policy: 'academy_participation',
  published_at: '2026-09-01T00:00:00', cancelled_at: null, cancellation_reason: null, completed_at: null,
  ...overrides,
})
const session = (overrides = {}) => ({
  id: 's1', event_id: 'e1', title: null, description: null, sequence: null, starts_at: '2026-10-10T13:00:00', ends_at: '2026-10-10T14:30:00',
  timezone: null, delivery_mode: 'online', venue_name: null, venue_address: null, status: 'scheduled', cancellation_reason: null,
  ...overrides,
})
const detail = (overrides = {}) => summary({ description: 'An open session.\n\nOn risk, before capital.', sessions: [session()], ...overrides })
const NOW = new Date('2026-10-01T00:00:00Z')

test('the Academy overview answers what it is, how it is open, when, how, and what next', () => {
  const html = render('/academy')
  assert.equal(html.match(/<h1/g).length, 1)
  assert.match(html, /<h1 id="page-title">Academy<\/h1>/)
  assert.match(html, /01 · Learn/)
  const sections = [...main(html).matchAll(/<section[^>]*aria-labelledby="([^"]+)"/g)].map(([, id]) => id)
  assert.deepEqual(sections, ['page-title', 'academy-door-title', 'academy-events-title', 'academy-method-title', 'academy-onward-title'])
  assert.match(html, /<a class="ws-button" href="#academy-events">See upcoming events<\/a>/)
  assert.match(html, /<section id="academy-events"/)
  assert.match(html, /<a class="ws-text-link" href="#academy-method">/)
  assert.match(html, /<section id="academy-method"/)
  assert.match(html, /<a class="ws-text-link" href="\/lab"[^>]*><span>About Lab/, 'a neutral link to Lab, not a funnel')
  for (const pillar of ['Market education', 'Risk', 'Research', 'Process', 'Professional development']) assert.match(html, new RegExp(`<h4>${pillar}</h4>`))
  for (const format of ['Open session', 'Workshop', 'Weekend bootcamp', 'Intensive bootcamp']) assert.match(html, new RegExp(`<h4>${format}</h4>`))
})

test('the Academy overview makes no claims, prices or pressure', () => {
  const page = text(main(render('/academy')))
  assert.doesNotMatch(page, /sign ?up|log ?in|join wolvstreet|get started|testimonial|trusted by|world-class|guarantee[ds]? |financial freedom|unlock|master the markets|limited|hurry|%|₹|\$|\d+ (students|participants|members)/i)
  assert.doesNotMatch(page, /Intelligence|blockchain|WINR|token|DeFi|Network/, 'future layers stay off Academy')
  assert.match(page, /not a signal service, a brokerage, a funded-trader or payout programme, or investment advice/)
})

test('the Academy calendar renders its loading state first', () => {
  assert.match(render('/academy'), /<div class="ws-events" aria-live="polite" aria-busy="true"><p class="ws-events-message ws-info">Loading the Academy calendar\.<\/p><\/div>/)
})

test('the calendar lists events as links, or says plainly that there are none or that it failed', async () => {
  const { default: EventList } = await server.ssrLoadModule('/src/components/academy/EventList.jsx')
  const list = props => routed(createElement(EventList, { labelledBy: 'academy-events-title', now: NOW, ...props }))

  const ready = list({ status: 'ready', events: [summary(), summary({ id: 'e2', slug: 'weekend', title: 'Market Structure Weekend', event_type: 'weekend_bootcamp', delivery_mode: 'hybrid', capacity_state: 'waitlist', summary: null })] })
  assert.match(ready, /aria-busy="false"/)
  assert.match(ready, /<ol class="ws-events-list" aria-labelledby="academy-events-title">/)
  assert.match(ready, /<h3 class="ws-event-title"><a href="\/academy\/events\/risk-fundamentals"[^>]*>Risk Management Fundamentals<\/a><\/h3>/)
  assert.match(ready, /<a href="\/academy\/events\/weekend"[^>]*>Market Structure Weekend<\/a>/)
  assert.match(ready, /Open session · Online/)
  assert.match(ready, /Weekend bootcamp · Online and in person/)
  assert.match(ready, /<time dateTime="2026-10-10T13:00:00.000Z">Sat 10 Oct 2026<\/time>/)
  assert.match(ready, /18:30–20:00 GMT\+5:30/)
  assert.match(ready, /Places available/)
  assert.match(ready, /Full — waitlist open/)
  assert.equal(ready.match(/<li class="ws-event ws-event-linked">/g).length, 2)

  const empty = list({ status: 'ready', events: [] })
  assert.match(empty, /No upcoming Academy events are published at the moment\./)
  assert.doesNotMatch(empty, /<ol|<li/)

  const error = list({ status: 'error', events: [], retry: () => {} })
  assert.match(error, /The Academy calendar could not be loaded just now\./)
  assert.match(error, /<button type="button" class="ws-text-link"><span>Try again<\/span><\/button>/)
  assert.doesNotMatch(error, /<li/)
})

test('an event route renders inside the shell and loads before it shows anything about the event', () => {
  const html = render('/academy/events/risk-fundamentals')
  assert.equal(html.match(/<h1/g).length, 1)
  assert.match(html, /<main id="main" class="ws-main" tabindex="-1">/)
  assert.match(html, /aria-busy="true"[\s\S]*<h1 id="page-title">Academy event<\/h1><p class="ws-info ws-event-state">Loading the event\.<\/p>/)
  assert.match(html, /<a class="ws-text-link ws-event-back" href="\/academy"[^>]*>/)
  assert.match(header(html), /aria-current="page"[^>]*href="\/academy"|href="\/academy"[^>]*aria-current="page"/, 'Academy stays current in the navigation')
})

test('an event states what it is and when, in its own timezone, with the zone named', async () => {
  const { EventPage } = await server.ssrLoadModule('/src/pages/AcademyEvent.jsx')
  const html = routed(createElement(EventPage, { status: 'ready', event: detail({ registration_closes_at: '2026-10-10T12:00:00' }), now: NOW }))
  assert.equal(html.match(/<h1/g).length, 1)
  assert.match(html, /<article class="ws-section ws-event-page" aria-labelledby="page-title">/)
  assert.match(html, /<p class="ws-info">Academy · Open session · Online<\/p><h1 id="page-title">Risk Management Fundamentals<\/h1>/)
  assert.match(html, /<p class="ws-event-lead">Position sizing and drawdown\.<\/p>/)
  const facts = [...html.matchAll(/<div><dt class="ws-info">([^<]+)<\/dt><dd>(.*?)<\/dd><\/div>/g)].map(([, term, value]) => [term, text(value)])
  assert.deepEqual(facts, [
    ['Date', 'Sat 10 Oct 2026'],
    ['Time', '18:30–20:00 GMT+5:30'],
    ['Timezone', 'Asia/Kolkata · GMT+5:30'],
    ['Format', 'Open session'],
    ['Delivery', 'Online'],
    ['Registration closes', 'Sat 10 Oct 2026, 17:30 GMT+5:30'],
  ])
  assert.match(html, /<time dateTime="2026-10-10T13:00:00.000Z">/)
  assert.match(html, /All times are in the event’s timezone\./)
  assert.match(html, /<div class="ws-event-prose"><p>An open session\.<\/p><p>On risk, before capital\.<\/p><\/div>/)
  assert.doesNotMatch(html, /event-sessions-title/, 'a lone untitled session only repeats the event')
})

test('registration is stated as a state, and the action is an intent-bearing entry to the destination', async () => {
  const { EventPage } = await server.ssrLoadModule('/src/pages/AcademyEvent.jsx')
  const page = (overrides, policy) => routed(createElement(EventPage, { status: 'ready', event: detail(overrides), now: NOW, policy }))
  const block = html => html.match(/<section class="ws-event-register[^"]*"[^>]*>([\s\S]*?)<\/section>/)[1]

  const open = page()
  assert.match(open, /<p class="ws-info ws-event-state"><span class="ws-visually-hidden">Registration: <\/span>Places available<\/p>/)
  assert.match(block(open), /<p class="ws-event-register-state">Places available<\/p><p class="ws-event-register-note">Registration is free\.<\/p>/)
  // I-2 (Issue #106 Slice D-b): the registration destination, entered with the event's intent.
  assert.match(block(open), /<a class="ws-button" aria-describedby="event-account-note" href="\/my-academy\/register\/risk-fundamentals\?intent=academy\.event\.register&amp;slug=risk-fundamentals"[^>]*><span>Register<span class="ws-visually-hidden"> for Risk Management Fundamentals<\/span><\/span><span aria-hidden="true">→<\/span><\/a>/)
  assert.match(block(open), /id="event-account-note">Registering uses your WOLVSTREET account\. You can sign in or create one on the next step, then confirm your registration\./)
  assert.doesNotMatch(open, /href="\/access"/, 'no longer a detour through Access')

  assert.match(block(page({ capacity_state: 'waitlist' })), /Full — waitlist open[\s\S]*<span>Join waitlist<span/)

  for (const [overrides, label] of [
    [{ capacity_state: 'full' }, 'Full'],
    [{ registration_open: false, registration_closes_at: '2026-09-30T00:00:00' }, 'Registration closed'],
    [{ registration_open: false }, 'Registration not yet open'],
    [{ registration_open: false, registration_opens_at: '2026-10-05T04:00:00' }, 'Registration not yet open'],
    [{ registration_open: false, registration_opens_at: '2026-10-05T04:00:00', participation_policy: null }, 'Registration not available'],
    [{ status: 'cancelled', registration_open: false, cancellation_reason: 'Speaker unavailable.' }, 'Cancelled'],
    [{ status: 'completed', registration_open: false }, 'Event has taken place'],
  ]) {
    const html = block(page(overrides))
    assert.match(html, new RegExp(`<p class="ws-event-register-state">${label}</p>`), label)
    assert.doesNotMatch(html, /ws-button|href="\/access"|my-academy/, `${label}: no registration action`)
    assert.match(html, /<a class="ws-text-link" href="\/academy"[^>]*><span>See other Academy events/, `${label}: a way on`)
  }
  // Issue #106 F1: a date only for a covered event once discovery says a version is published.
  const future = { registration_open: false, registration_opens_at: '2026-10-05T04:00:00' }
  assert.match(block(page(future, 'published')), /Registration opens Mon 5 Oct 2026, 09:30 GMT\+5:30\./)
  for (const policy of [undefined, 'unknown', 'unpublished']) {
    assert.doesNotMatch(block(page(future, policy)), /Registration opens|no longer taking/, `policy ${policy}: no date, not closed`)
  }
  assert.doesNotMatch(block(page({ ...future, participation_policy: null }, 'published')), /Registration opens/, 'uncovered: never a date')
  assert.doesNotMatch(block(page({ registration_open: false })), /no longer taking/, 'not "closed" before the window ends')
  assert.match(block(page({ registration_open: false, registration_closes_at: '2026-09-30T00:00:00' })), /This event is no longer taking registrations\./)
  assert.match(block(page({ status: 'cancelled', registration_open: false, cancellation_reason: 'Speaker unavailable.' })), /Speaker unavailable\./)
  assert.doesNotMatch(page({ capacity_state: 'full' }), /\d+ (places|seats)|left|countdown/i)
})

test('sessions are listed with their own times, venue and cancellation', async () => {
  const { EventPage } = await server.ssrLoadModule('/src/pages/AcademyEvent.jsx')
  const html = routed(createElement(EventPage, {
    status: 'ready', now: NOW,
    event: detail({
      event_type: 'weekend_bootcamp', delivery_mode: 'hybrid', starts_at: '2026-10-17T04:30:00', ends_at: '2026-10-18T11:30:00',
      sessions: [
        session({ id: 's1', title: 'Day one', starts_at: '2026-10-17T04:30:00', ends_at: '2026-10-17T11:30:00', delivery_mode: 'physical', venue_name: 'Financial Centre', venue_address: 'Mumbai' }),
        session({ id: 's2', title: null, starts_at: '2026-10-18T09:00:00', ends_at: '2026-10-18T10:00:00', timezone: 'Europe/London', status: 'cancelled', cancellation_reason: 'Moved.' }),
      ],
    }),
  }))
  assert.match(html, /<h2 class="ws-event-section-title" id="event-sessions-title">Sessions<\/h2>/)
  const rows = html.split('<li class="ws-event-session').slice(1)
  assert.equal(rows.length, 2)
  assert.match(rows[0], /<h3>Day one<\/h3>[\s\S]*Sat 17 Oct 2026<\/time> · 10:00–17:00 GMT\+5:30[\s\S]*In person[\s\S]*Financial Centre, Mumbai/)
  assert.match(rows[1], /^ is-cancelled">/)
  assert.match(rows[1], /<h3>Session 2<\/h3>[\s\S]*Sun 18 Oct 2026<\/time> · 10:00–11:00 BST/, 'a session keeps its own timezone')
  assert.match(rows[1], /Online · Cancelled[\s\S]*Moved\./)
  assert.match(html, /<dt class="ws-info">Date<\/dt><dd><time[^>]*>17–18 Oct 2026<\/time>/, 'the event spans its sessions')
})

test('an event page shows only public fields, even if more arrive', async () => {
  const { EventPage } = await server.ssrLoadModule('/src/pages/AcademyEvent.jsx')
  const leaked = detail({
    join_url: 'https://meet.example/secret', join_instructions: 'Passcode 1234', notes: 'internal note', created_by: 'actor-7', capacity: 40, registration_count: 12,
    sessions: [session({ title: 'Only session', join_url: 'https://meet.example/secret', join_instructions: 'Passcode 1234' })],
  })
  const html = routed(createElement(EventPage, { status: 'ready', event: leaked, now: NOW }))
  assert.doesNotMatch(html, /meet\.example|Passcode|internal note|actor-7|\b40\b|\b12\b/)
})

test('a missing event and a failed load each say so and offer a way back', async () => {
  const { EventPage } = await server.ssrLoadModule('/src/pages/AcademyEvent.jsx')
  const missing = routed(createElement(EventPage, { status: 'not-found', event: null }))
  assert.match(missing, /<h1 id="page-title">Event not found<\/h1>/)
  assert.match(missing, /This Academy event does not exist or is not public\./)
  assert.match(missing, /href="\/academy"[^>]*><span>See other Academy events/)
  assert.doesNotMatch(missing, /<button/)

  const failed = routed(createElement(EventPage, { status: 'error', event: null, retry: () => {} }))
  assert.match(failed, /<h1 id="page-title">Academy event<\/h1>/)
  assert.match(failed, /This event could not be loaded just now\./)
  assert.match(failed, /<button type="button" class="ws-text-link"><span>Try again<\/span><\/button>/)
  assert.equal(failed.match(/<h1/g).length, 1)
})
