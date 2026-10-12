import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'

// Milestone B-3 (Issue #106): the read-only registration roster on an admin
// event page. It shows exactly what the endpoint returned, grouped by
// status, with the waitlist in the service's FIFO order; never an ID or a
// cancellation reason, never a stale timestamp, and a read that is loading
// or failed never looks empty. The browser suite (e2e/adminRoster.spec.js)
// drives the real API.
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

const rules = () => load('/src/components/admin/adminRoster.js')
const page = async () => (await load('/src/pages/admin/AdminRoster.jsx'))
const text = html => html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim()

const EVENT = Object.freeze({ id: 'e0000000-0000-4000-8000-000000000000', timezone: 'Asia/Kolkata' })
let serial = 0
function registration(fields = {}) {
  serial += 1
  return {
    id: `0000000${serial}-aaaa-4bbb-8ccc-${String(serial).padStart(12, '0')}`,
    event_id: EVENT.id,
    participant_id: `p${serial}-participant-id`,
    user_id: `u${serial}-user-id`,
    user_email: `person${serial}@example.com`,
    user_full_name: `Person ${serial}`,
    participant_status: 'active',
    status: 'confirmed',
    source: 'self_service',
    registered_at: '2026-10-01T04:30:00',
    confirmed_at: '2026-10-01T04:30:00',
    waitlisted_at: null,
    cancelled_at: null,
    cancelled_by: null,
    cancelled_by_id: null,
    cancellation_reason: null,
    acknowledgement: { policy_version: 'draft-academy-participation', acknowledged_at: '2026-10-01T04:30:00' },
    created_at: '2026-10-01T04:30:00',
    updated_at: '2026-10-01T04:30:00',
    ...fields,
  }
}
const names = group => group.rows.map(row => row.name)

test('grouped Confirmed, Waitlisted, Cancelled; confirmed and cancelled keep the response order', async () => {
  const { rosterGroups } = await rules()
  const list = [
    registration({ user_full_name: 'C1', status: 'cancelled', cancelled_at: '2026-10-02T00:00:00', cancelled_by: 'participant' }),
    registration({ user_full_name: 'A2' }),
    registration({ user_full_name: 'A1', registered_at: '2026-10-03T00:00:00' }),
    registration({ user_full_name: 'C2', status: 'cancelled', cancelled_at: '2026-09-01T00:00:00', cancelled_by: 'admin' }),
    registration({ user_full_name: 'W1', status: 'waitlisted', waitlisted_at: '2026-10-05T00:00:00' }),
  ]
  const groups = rosterGroups(list, EVENT)
  assert.deepEqual(groups.map(group => group.heading), ['Confirmed', 'Waitlisted · in waitlist order (earliest first)', 'Cancelled'])
  assert.deepEqual(names(groups[0]), ['A2', 'A1'], 'response order, not re-sorted')
  assert.deepEqual(names(groups[2]), ['C1', 'C2'], 'response order, not by cancellation time')
  assert.deepEqual(rosterGroups([registration()], EVENT).map(group => group.status), ['confirmed'], 'empty groups are omitted')
})

test('the waitlist is in FIFO order: waitlisted_at, then id; a missing time goes last in response order', async () => {
  const { rosterGroups } = await rules()
  const waitlisted = (name, at, id) => registration({ user_full_name: name, status: 'waitlisted', confirmed_at: null, waitlisted_at: at, ...(id && { id }) })
  // In registration order (the unfiltered response), as the endpoint returns them.
  const list = [
    waitlisted('Six digits', '2026-10-05T10:00:00.250000', 'dddddddd-0000-4000-8000-000000000000'),
    waitlisted('Tie b', '2026-10-05T09:00:00', 'bbbbbbbb-0000-4000-8000-000000000000'),
    waitlisted('No time 1', null),
    waitlisted('Tie a', '2026-10-05T09:00:00', 'aaaaaaaa-0000-4000-8000-000000000000'),
    waitlisted('Earliest', '2026-10-05T08:59:59.999999'),
    waitlisted('No time 2', null),
    waitlisted('Two digits', '2026-10-05T10:00:00.25', 'cccccccc-0000-4000-8000-000000000000'),
    waitlisted('Whole', '2026-10-05T10:00:00'),
    waitlisted('Next second', '2026-10-05T10:00:01'),
  ]
  const [group] = rosterGroups(list, EVENT)
  assert.deepEqual(names(group), ['Earliest', 'Tie a', 'Tie b', 'Whole', 'Two digits', 'Six digits', 'Next second', 'No time 1', 'No time 2'],
    'by time (.25 and .250000 are the same time, so the id decides), rows without a time last in response order')
})

test('only the current status’s time is shown; a re-activated row’s stale confirmed_at never appears', async () => {
  const { rosterRow } = await rules()
  const requeued = rosterRow(registration({
    status: 'waitlisted', registered_at: '2026-10-01T04:30:00', confirmed_at: '2026-10-01T04:30:00', waitlisted_at: '2026-10-04T04:30:00',
  }), EVENT)
  assert.equal(requeued.status, 'Waitlisted, no place yet · since Sun 4 Oct 2026, 10:00 GMT+5:30')
  assert.equal(requeued.registered, 'First registered Thu 1 Oct 2026, 10:00 GMT+5:30')
  assert.ok(!Object.values(requeued).join(' ').includes('Confirmed'))
  const confirmed = rosterRow(registration({ confirmed_at: '2026-10-02T04:30:00', cancelled_at: '2026-09-30T04:30:00' }), EVENT)
  assert.equal(confirmed.status, 'Confirmed · since Fri 2 Oct 2026, 10:00 GMT+5:30')
  assert.ok(!Object.values(confirmed).join(' ').includes('30 Sep'), 'an old cancellation time is not shown')
})

test('cancelled rows name who cancelled and when, and never the reason', async () => {
  const { rosterGroups, rosterRow } = await rules()
  const base = { status: 'cancelled', cancelled_at: '2026-10-03T04:30:00', cancellation_reason: 'E2E private reason' }
  const byParticipant = registration({ ...base, cancelled_by: 'participant' })
  const byAdmin = registration({ ...base, cancelled_by: 'admin', cancellation_reason: 'Admin wrote this' })
  assert.equal(rosterRow(byParticipant, EVENT).status, 'Cancelled by the participant · Sat 3 Oct 2026, 10:00 GMT+5:30')
  assert.equal(rosterRow(byAdmin, EVENT).status, 'Cancelled by an administrator · Sat 3 Oct 2026, 10:00 GMT+5:30')
  assert.equal(rosterRow(registration({ ...base, cancelled_by: null }), EVENT).status, 'Cancelled · Sat 3 Oct 2026, 10:00 GMT+5:30')
  const model = JSON.stringify(rosterGroups([byParticipant, byAdmin], EVENT))
  assert.ok(!model.includes('E2E private reason') && !model.includes('Admin wrote this'), 'the reason is not in the model')
  assert.ok(!model.includes('cancellation_reason'))
  const { RosterList } = await page()
  const html = renderToStaticMarkup(createElement(RosterList, { event: EVENT, registrations: [byParticipant, byAdmin] }))
  assert.ok(!html.includes('E2E private reason') && !html.includes('Admin wrote this'), 'the reason is not in the markup')
})

test('the acknowledgement: the current version and time when present, a fixed line when null, nothing inferred', async () => {
  const { rosterRow } = await rules()
  assert.equal(rosterRow(registration(), EVENT).acknowledgement, 'Policy acknowledged: draft-academy-participation · Thu 1 Oct 2026, 10:00 GMT+5:30')
  assert.equal(rosterRow(registration(), { ...EVENT, timezone: 'Mars/Base' }).acknowledgement,
    'Policy acknowledged: draft-academy-participation · Thu 1 Oct 2026, 04:30 UTC', 'an unknown zone is labelled UTC')
  for (const status of ['confirmed', 'waitlisted', 'cancelled']) {
    assert.equal(rosterRow(registration({ status, acknowledgement: null }), EVENT).acknowledgement,
      'No acknowledgement record is available for this registration.', status)
  }
  assert.ok(!rosterRow(registration(), EVENT).acknowledgement.toLowerCase().includes('history'))
})

// F-2 (Issue #106): the policy identifier is case-sensitive, so the secondary
// lines are body text, never the uppercase label style (.ws-info).
test('the first-registration and acknowledgement lines keep their case: body text, not the uppercase label style', async () => {
  const { RosterList } = await page()
  const html = renderToStaticMarkup(createElement(RosterList, { event: EVENT, registrations: [registration()] }))
  const row = html.match(/<li class="ws-admin-registration">([\s\S]*?)<\/li>/)[1]
  assert.match(row, /<p class="ws-admin-registration-meta">First registered [^<]+<\/p>/)
  assert.match(row, /<p class="ws-admin-registration-meta">Policy acknowledged: draft-academy-participation · [^<]+<\/p>/)
  assert.doesNotMatch(row, /class="ws-info"/, 'no roster row text uses the uppercase label style')
  const css = await (await import('node:fs/promises')).readFile(new URL('../src/pages/admin/Admin.css', import.meta.url), 'utf8')
  const rule = css.match(/\.ws-admin-registration-meta \{([^}]*)\}/)?.[1]
  assert.ok(rule, 'the line has its own rule')
  assert.doesNotMatch(rule, /text-transform|font-stretch/, 'no case or width transform')
})

test('an unknown status keeps its raw value in its own group after Cancelled; nothing is dropped', async () => {
  const { rosterCount, rosterGroups } = await rules()
  const list = [registration({ status: 'pending_review' }), registration({ status: 'cancelled', cancelled_by: 'participant', cancelled_at: '2026-10-02T00:00:00' })]
  const groups = rosterGroups(list, EVENT)
  assert.deepEqual(groups.map(group => group.heading), ['Cancelled', 'Other status: pending_review'])
  assert.equal(groups[1].rows[0].status, 'pending_review')
  assert.equal(rosterCount(list), '2 registrations: 0 confirmed, 0 waitlisted, 1 cancelled, 1 other')
})

test('the count line, the suspended marker and a missing name', async () => {
  const { rosterCount, rosterRow } = await rules()
  assert.equal(rosterCount([]), null)
  assert.equal(rosterCount([registration()]), '1 registration: 1 confirmed, 0 waitlisted, 0 cancelled')
  assert.equal(rosterCount([
    registration(), registration({ status: 'waitlisted', waitlisted_at: '2026-10-02T00:00:00' }),
    registration({ status: 'waitlisted', waitlisted_at: '2026-10-03T00:00:00' }), registration({ status: 'cancelled' }),
  ]), '4 registrations: 1 confirmed, 2 waitlisted, 1 cancelled')
  assert.equal(rosterRow(registration({ participant_status: 'suspended' }), EVENT).suspended, 'Academy access suspended')
  assert.equal(rosterRow(registration(), EVENT).suspended, null)
  assert.equal(rosterRow(registration({ user_full_name: '  ' }), EVENT).name, 'No name given')
})

test('the rendered roster never contains an ID or a hidden field', async () => {
  const { RosterList } = await page()
  const list = [registration({ cancelled_by_id: 'admin-actor-id', status: 'cancelled', cancelled_by: 'admin', cancelled_at: '2026-10-02T00:00:00' }), registration()]
  const html = renderToStaticMarkup(createElement(RosterList, { event: EVENT, registrations: list }))
  for (const item of list) {
    for (const value of [item.id, item.event_id, item.participant_id, item.user_id]) assert.ok(!html.includes(value), value)
  }
  assert.ok(!html.includes('admin-actor-id'))
  assert.ok(!html.includes('self_service'), 'the source is not shown')
  assert.ok(!html.includes('<button'), 'no row controls')
  assert.match(text(html), /Person \d+ person\d+@example\.com Cancelled by an administrator/)
})

test('every state renders distinctly: loading and failure never show the empty line or a count', async () => {
  const { default: EventRoster } = await page()
  const { ROSTER_STATES } = await rules()
  const render = registrations => renderToStaticMarkup(createElement(EventRoster, { event: EVENT, registrations: { reload: () => {}, ...registrations } }))
  const loading = render({ status: 'loading', data: null })
  assert.ok(loading.includes(ROSTER_STATES.loading) && loading.includes('aria-busy="true"'))
  for (const html of [loading, render({ status: 'error', data: null }), render({ status: 'not-found', data: null }), render({ status: 'ready', data: null })]) {
    assert.ok(!html.includes(ROSTER_STATES.empty), 'not empty')
    assert.ok(!/registrations?:/.test(text(html)), 'no count')
    assert.ok(!html.includes('Refresh registrations'))
  }
  for (const failed of ['error', 'not-found']) {
    const html = render({ status: failed, data: null })
    assert.ok(html.includes(ROSTER_STATES.error) && html.includes('Try again'), failed)
  }
  const empty = render({ status: 'ready', data: [] })
  assert.ok(empty.includes(ROSTER_STATES.empty) && empty.includes('Refresh registrations'))
  assert.ok(!/registrations?:/.test(text(empty)))
  const populated = render({ status: 'ready', data: [registration()] })
  assert.ok(text(populated).includes('1 registration: 1 confirmed, 0 waitlisted, 0 cancelled'))
  assert.ok(!populated.includes(ROSTER_STATES.empty))
  assert.equal((populated.match(/<button/g) ?? []).length, 1, 'Refresh is the only button')
})

test('the V1 roster is unpaginated: a 250-row response renders every row', async () => {
  const { RosterList } = await page()
  const list = Array.from({ length: 250 }, (_, index) => registration({ user_full_name: `Row ${index}` }))
  const html = renderToStaticMarkup(createElement(RosterList, { event: EVENT, registrations: list }))
  assert.equal((html.match(/<li /g) ?? []).length, 250)
  assert.ok(html.includes('Row 0') && html.includes('Row 249'))
})
