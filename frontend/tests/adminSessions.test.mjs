import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { after, before, test } from 'node:test'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { createServer } from 'vite'

// Milestone B-2a (Issue #106): event-zone wall-clock time (temporal-polyfill),
// the registration window, and sessions in the admin console. The time
// helper is checked against an independent oracle, Intl's own formatting of
// the computed instant back in the zone, and in a process whose timezone is
// deliberately different from every event zone.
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

const time = () => load('/src/components/admin/eventTime.js')
const text = html => html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim()
const inRouter = element => renderToStaticMarkup(createElement(MemoryRouter, null, element))

// The oracle: how an instant reads in `zone`, by Intl alone.
function wallByIntl(iso, zone) {
  const values = {}
  const format = new Intl.DateTimeFormat('en-CA', { timeZone: zone, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })
  for (const { type, value } of format.formatToParts(new Date(iso))) values[type] = value
  return `${values.year}-${values.month}-${values.day}T${values.hour}:${values.minute}`
}

const ORDINARY = [
  ['2026-10-11T19:30', 'Asia/Kolkata', '2026-10-11T14:00:00Z'],
  ['2026-10-11T12:00', 'Asia/Calcutta', '2026-10-11T06:30:00Z'],
  ['2026-10-11T09:00', 'UTC', '2026-10-11T09:00:00Z'],
  ['2026-07-01T18:00', 'Europe/London', '2026-07-01T17:00:00Z'],
  ['2026-12-01T09:15', 'America/New_York', '2026-12-01T14:15:00Z'],
  ['2026-10-04T03:00', 'Australia/Lord_Howe', '2026-10-03T16:00:00Z'],
  ['2026-12-31T23:30', 'Asia/Kolkata', '2026-12-31T18:00:00Z'],
  ['2027-01-01T00:15', 'Pacific/Auckland', '2026-12-31T11:15:00Z'],
  ['2026-03-29T03:00', 'Europe/London', '2026-03-29T02:00:00Z'],
]
const GAPS = [['2026-03-08T02:30', 'America/New_York'], ['2026-03-29T01:30', 'Europe/London'], ['2026-10-04T02:15', 'Australia/Lord_Howe']]
const OVERLAPS = [
  ['2026-11-01T01:30', 'America/New_York', ['2026-11-01T05:30:00Z', '2026-11-01T06:30:00Z']],
  ['2026-10-25T01:30', 'Europe/London', ['2026-10-25T00:30:00Z', '2026-10-25T01:30:00Z']],
  ['2026-04-05T01:45', 'Australia/Lord_Howe', ['2026-04-04T14:45:00Z', '2026-04-04T15:15:00Z']],
]

test('ordinary wall times resolve to one instant, and read back the same by Intl', async () => {
  const { resolveWallTime, wallTimeOf } = await time()
  for (const [wall, zone, iso] of ORDINARY) {
    const resolved = resolveWallTime(wall, zone)
    assert.deepEqual(resolved, { kind: 'ok', iso, epochMs: Date.parse(iso) }, `${zone} ${wall}`)
    assert.equal(wallByIntl(resolved.iso, zone), wall, `${zone} ${wall}: the oracle agrees`)
    assert.equal(wallTimeOf(iso.replace('Z', ''), zone), wall, `${zone}: the naive UTC value prefills the same wall time`)
  }
})

test('a DST gap is refused in words; an overlap gives two labelled instants and no default', async () => {
  const { resolveWallTime, fieldInstant } = await time()
  for (const [wall, zone] of GAPS) {
    const resolved = resolveWallTime(wall, zone)
    assert.equal(resolved.kind, 'gap', `${zone} ${wall}`)
    assert.match(resolved.message, new RegExp(`doesn’t exist in ${zone.replace('/', '\\/')}: the clocks go forward then`))
    assert.deepEqual(fieldInstant(wall, zone), { error: resolved.message })
  }
  assert.equal(resolveWallTime('2026-03-29T01:30', 'Europe/London').message,
    '01:30 on Sun 29 Mar 2026 doesn’t exist in Europe/London: the clocks go forward then. Choose another time.')
  for (const [wall, zone, isos] of OVERLAPS) {
    const resolved = resolveWallTime(wall, zone)
    assert.equal(resolved.kind, 'overlap', `${zone} ${wall}`)
    assert.deepEqual(resolved.options.map(option => option.iso), isos)
    for (const option of resolved.options) assert.equal(wallByIntl(option.iso, zone), wall, 'both read as the entered time')
    assert.deepEqual(fieldInstant(wall, zone), { error: 'This time occurs twice: choose which one.' }, 'never a default')
    assert.deepEqual(fieldInstant(wall, zone, isos[1]), { iso: isos[1], epochMs: Date.parse(isos[1]) })
    assert.deepEqual(fieldInstant(wall, zone, 'something-else'), { error: 'This time occurs twice: choose which one.' })
  }
  const [first, second] = resolveWallTime('2026-11-01T01:30', 'America/New_York').options
  assert.equal(first.label, 'Sun 1 Nov 2026, 01:30 GMT-4, the first occurrence (05:30 UTC)')
  assert.equal(second.label, 'Sun 1 Nov 2026, 01:30 GMT-5, the second occurrence (06:30 UTC)')
  assert.equal(resolveWallTime('2026-04-05T01:45', 'Australia/Lord_Howe').options[1].label,
    'Sun 5 Apr 2026, 01:45 GMT+10:30, the second occurrence (15:15 UTC on Sat 4 Apr 2026)')
})

test('malformed input and unknown zones are refused, never guessed', async () => {
  const { fieldInstant, resolveWallTime } = await time()
  assert.deepEqual(resolveWallTime('', 'UTC'), { kind: 'empty' })
  for (const wall of ['2026-02-30T10:00', '2026-13-01T10:00', '2026-10-11', '2026-10-11T24:00', '2026-10-11 10:00', '2026-10-11T10:00:00', 'soon']) {
    assert.equal(resolveWallTime(wall, 'UTC').kind, 'invalid', wall)
  }
  assert.equal(resolveWallTime('2026-10-11T10:00', 'Mars/Base').kind, 'invalid-zone')
  assert.match(fieldInstant('2026-10-11T10:00', 'Mars/Base').error, /Mars\/Base isn’t a timezone this browser knows/)
  assert.deepEqual(fieldInstant('', 'UTC'), { empty: true })
})

test('the process timezone takes no part: the same answers under TZ=Pacific/Auckland', async () => {
  const { resolveWallTime } = await time()
  const cases = [...ORDINARY, ...GAPS, ...OVERLAPS].map(([wall, zone]) => [wall, zone])
  const here = JSON.stringify(cases.map(([wall, zone]) => resolveWallTime(wall, zone)))
  const module = pathToFileURL(fileURLToPath(new URL('../src/components/admin/eventTime.js', import.meta.url))).href
  const script = `const { resolveWallTime } = await import(${JSON.stringify(module)});
    process.stdout.write(JSON.stringify(Intl.DateTimeFormat().resolvedOptions().timeZone) + '\\n' + JSON.stringify(${JSON.stringify(cases)}.map(([w, z]) => resolveWallTime(w, z))))`
  for (const zone of ['Pacific/Auckland', 'America/Los_Angeles']) {
    const [reported, there] = execFileSync(process.execPath, ['--input-type=module', '-e', script], { env: { ...process.env, TZ: zone }, encoding: 'utf8' }).split('\n')
    assert.equal(JSON.parse(reported), zone, 'the child really runs in that zone')
    assert.equal(there, here, zone)
  }
})

const EVENT = Object.freeze({
  id: '0b6f3c1e-7d2a-4f7e-9a51-2c3d4e5f6a7b', slug: 'market-structure', title: 'Market structure', summary: null, description: null,
  event_type: 'workshop', status: 'draft', delivery_mode: 'online', capacity: null, waitlist_enabled: false,
  registration_opens_at: '2026-10-20T04:30:00', registration_closes_at: null, timezone: 'Asia/Kolkata', participation_policy: null,
  published_at: null, cancelled_at: null, completed_at: null, cancellation_reason: null,
  created_by_id: 'a', updated_by_id: 'a', created_at: '2026-10-11T06:00:00', updated_at: '2026-10-11T06:00:00',
})

test('the registration window: entered in the event zone, sent only when changed, null when cleared', async () => {
  const { createBody, emptyForm, formFromEvent, updateBody, validateForm, windowLocked } = await load('/src/components/admin/adminEvents.js')
  const base = { ...emptyForm(), slug: 'a', title: 'A', event_type: 'workshop', delivery_mode: 'online' }
  assert.ok(!('registration_opens_at' in createBody(base)) && !('registration_closes_at' in createBody(base)), 'empty: the backend defaults')
  assert.deepEqual(
    (({ registration_opens_at: o, registration_closes_at: c }) => [o, c])(createBody({ ...base, opens: '2026-10-20T10:00', closes: '2026-10-25T18:30' })),
    ['2026-10-20T04:30:00Z', '2026-10-25T13:00:00Z'],
  )
  assert.equal(createBody({ ...base, timezone: 'Europe/London', opens: '2026-10-20T10:00' }).registration_opens_at, '2026-10-20T09:00:00Z', 'read in the chosen zone')
  assert.deepEqual(validateForm({ ...base, opens: '2026-10-25T10:00', closes: '2026-10-20T10:00' }), { registration_closes_at: 'Registration must close after it opens.' })
  assert.ok(validateForm({ ...base, timezone: 'Europe/London', opens: '2026-03-29T01:30' }).registration_opens_at, 'a gap')
  assert.ok(validateForm({ ...base, timezone: 'Europe/London', opens: '2026-10-25T01:30' }).registration_opens_at, 'an overlap needs a choice')
  assert.equal(createBody({ ...base, timezone: 'Europe/London', opens: '2026-10-25T01:30', opensChoice: '2026-10-25T01:30:00Z' }).registration_opens_at, '2026-10-25T01:30:00Z')

  const form = formFromEvent(EVENT)
  assert.equal(form.opens, '2026-10-20T10:00', 'prefilled in the event zone')
  assert.equal(form.closes, '')
  assert.deepEqual(updateBody(EVENT, form), {}, 'untouched: nothing sent')
  assert.deepEqual(updateBody(EVENT, { ...form, opens: '' }), { registration_opens_at: null }, 'cleared: an explicit null')
  assert.deepEqual(updateBody(EVENT, { ...form, closes: '2026-10-28T09:00' }), { registration_closes_at: '2026-10-28T03:30:00Z' })
  // Changing the zone of a draft locks the window for that save: nothing about it is sent.
  const moved = { ...form, timezone: 'Europe/London', opens: '' }
  assert.equal(windowLocked(EVENT, moved), true)
  assert.deepEqual(updateBody(EVENT, moved), { timezone: 'Europe/London' })
  assert.deepEqual(validateForm({ ...moved, opens: '2026-03-29T01:30' }, { lockWindow: true }), {})
})

const SESSION = Object.freeze({
  id: '7c1d2e3f-4a5b-4c6d-8e9f-0a1b2c3d4e5f', event_id: EVENT.id, title: null, description: null, sequence: null,
  starts_at: '2026-10-21T04:30:00', ends_at: '2026-10-21T06:30:00', timezone: null, delivery_mode: 'online',
  venue_name: null, venue_address: null, join_url: null, join_instructions: null, status: 'scheduled', cancellation_reason: null,
  created_by_id: 'a', updated_by_id: 'a', created_at: '2026-10-11T06:00:00', updated_at: '2026-10-11T06:00:00',
})

test('session rules: the entry zone, the event’s mode, a venue in person, the end after the start', async () => {
  const rules = await load('/src/components/admin/adminSessions.js')
  assert.equal(rules.entryZone(SESSION, EVENT), 'Asia/Kolkata')
  assert.equal(rules.entryZone({ ...SESSION, timezone: 'Europe/London' }, EVENT), 'Europe/London', 'a session’s own zone wins')
  assert.equal(rules.emptySessionForm(EVENT).delivery_mode, 'online', 'fixed to a non-hybrid event’s mode')
  const hybrid = { ...EVENT, delivery_mode: 'hybrid' }
  assert.equal(rules.emptySessionForm(hybrid).delivery_mode, '', 'chosen on a hybrid event')
  assert.deepEqual(rules.sessionModes(hybrid).map(([mode]) => mode), ['online', 'physical', 'hybrid'])

  const form = { ...rules.emptySessionForm(EVENT), starts: '2026-10-21T10:00', ends: '2026-10-21T12:00' }
  assert.deepEqual(rules.validateSessionForm(form, { event: EVENT, zone: 'Asia/Kolkata' }), {})
  assert.deepEqual(rules.sessionCreateBody(form, 'Asia/Kolkata'), { starts_at: '2026-10-21T04:30:00Z', ends_at: '2026-10-21T06:30:00Z', delivery_mode: 'online' })
  const errors = form2 => Object.keys(rules.validateSessionForm(form2, { event: EVENT, zone: 'Asia/Kolkata' })).sort()
  assert.deepEqual(errors({ ...form, ends: '2026-10-21T10:00' }), ['ends_at'])
  assert.deepEqual(errors({ ...form, starts: '', ends: '' }), ['ends_at', 'starts_at'])
  assert.deepEqual(errors({ ...form, delivery_mode: 'physical' }), ['delivery_mode', 'venue_address', 'venue_name'])
  assert.deepEqual(errors({ ...form, join_url: 'zoom.example/123' }), ['join_url'])
  assert.deepEqual(errors({ ...form, join_url: 'javascript:alert(1)' }), ['join_url'])
  assert.deepEqual(errors({ ...form, sequence: '1.5' }), ['sequence'])
  assert.deepEqual(errors({ ...form, join_url: 'https://meet.example/abc', sequence: '-2' }), [])
  const physical = { ...rules.emptySessionForm(hybrid), starts: form.starts, ends: form.ends, delivery_mode: 'physical' }
  assert.deepEqual(Object.keys(rules.validateSessionForm(physical, { event: hybrid, zone: 'Asia/Kolkata' })).sort(), ['venue_address', 'venue_name'])
  assert.deepEqual(rules.validateSessionForm({ ...physical, venue_name: 'Hall', venue_address: '1 Road' }, { event: hybrid, zone: 'Asia/Kolkata' }), {})
})

test('a session edit sends only what changed, and a time only when its field changed', async () => {
  const rules = await load('/src/components/admin/adminSessions.js')
  const form = rules.sessionFormFromSession(SESSION, EVENT)
  assert.equal(form.starts, '2026-10-21T10:00')
  assert.deepEqual(rules.sessionUpdateBody(SESSION, EVENT, form), {})
  assert.deepEqual(rules.sessionUpdateBody(SESSION, EVENT, { ...form, title: ' Opening ' }), { title: 'Opening' })
  assert.deepEqual(rules.sessionUpdateBody(SESSION, EVENT, { ...form, starts: '2026-10-21T10:30' }), { starts_at: '2026-10-21T05:00:00Z' }, 'a reschedule')
  const completed = { ...SESSION, status: 'completed' }
  assert.equal(rules.timesEditable(completed), false)
  assert.deepEqual(rules.sessionUpdateBody(completed, EVENT, { ...rules.sessionFormFromSession(completed, EVENT), starts: '2026-10-21T11:00', title: 'Recap' }), { title: 'Recap' })
  assert.equal(rules.sessionEditable({ ...SESSION, status: 'cancelled' }, EVENT), false)
  assert.equal(rules.sessionEditable(SESSION, { ...EVENT, status: 'completed' }), false)
  // A stored second occurrence of an overlap is never rewritten by an untouched field.
  const london = { ...EVENT, timezone: 'Europe/London' }
  const late = { ...SESSION, starts_at: '2026-10-25T01:30:00', ends_at: '2026-10-25T03:00:00' }
  const lateForm = rules.sessionFormFromSession(late, london)
  assert.equal(lateForm.starts, '2026-10-25T01:30')
  assert.deepEqual(rules.sessionUpdateBody(late, london, { ...lateForm, title: 'Late' }), { title: 'Late' })
  assert.equal(rules.endsInFuture(SESSION, Date.parse('2026-10-21T06:00:00Z')), true)
  assert.equal(rules.endsInFuture(SESSION, Date.parse('2026-10-21T07:00:00Z')), false)
})

test('session refusals are read by status and code', async () => {
  const { adminFailure, SAVE_MESSAGES } = await load('/src/components/admin/adminEvents.js')
  for (const [error, kind] of [
    [{ status: 404, code: 'academy_session_not_found' }, 'not-found'],
    [{ status: 409, code: 'academy_session_not_editable' }, 'session-not-editable'],
    [{ status: 409, code: 'academy_invalid_session_transition' }, 'session-transition'],
    [{ status: 422, code: 'academy_invalid_session_settings' }, 'session-settings'],
    [{ status: 422, code: 'academy_invalid_cancellation' }, 'invalid-cancellation'],
  ]) {
    assert.equal(adminFailure(error), kind)
    assert.ok(SAVE_MESSAGES[kind] || kind === 'not-found', kind)
  }
  assert.match(SAVE_MESSAGES.unreachable, /the outcome is unknown/)
  assert.match(SAVE_MESSAGES.unreachable, /Reload to check/)
})

test('the time field names its zone, refuses a gap and asks about an overlap with nothing chosen', async () => {
  const { default: TimeField } = await load('/src/components/admin/TimeField.jsx')
  const field = props => renderToStaticMarkup(createElement(TimeField, { id: 't', name: 'starts_at', label: 'Starts', onChange: () => {}, onChoice: () => {}, choice: '', ...props }))
  const plain = field({ zone: 'Asia/Kolkata', value: '2026-10-21T10:00' })
  const input = plain.match(/<input[^>]*>/)[0]
  for (const attribute of ['id="t"', 'name="starts_at"', 'type="datetime-local"', 'value="2026-10-21T10:00"', 'aria-describedby="t-zone"']) assert.ok(input.includes(attribute), attribute)
  assert.doesNotMatch(input, /aria-invalid/)
  assert.match(text(plain), /^Starts Time in Asia\/Kolkata$/)
  const gap = field({ zone: 'Europe/London', value: '2026-03-29T01:30' })
  assert.match(gap, /aria-invalid="true"/)
  assert.match(text(gap), /01:30 on Sun 29 Mar 2026 doesn’t exist in Europe\/London/)
  const overlap = field({ zone: 'America/New_York', value: '2026-11-01T01:30' })
  assert.match(text(overlap), /This time occurs twice in America\/New_York\. Choose which one:/)
  assert.equal(overlap.match(/type="radio"/g).length, 2)
  assert.doesNotMatch(overlap, /checked/, 'nothing preselected')
  assert.match(text(overlap), /Sun 1 Nov 2026, 01:30 GMT-4, the first occurrence \(05:30 UTC\).*Sun 1 Nov 2026, 01:30 GMT-5, the second occurrence \(06:30 UTC\)/)
  const chosen = field({ zone: 'America/New_York', value: '2026-11-01T01:30', choice: '2026-11-01T06:30:00Z' })
  assert.deepEqual(chosen.match(/<input[^>]*type="radio"[^>]*>/g).map(radio => radio.includes('checked=""')), [false, true])
  assert.doesNotMatch(field({ zone: 'Europe/London', value: '2026-03-29T01:30', disabled: true }), /doesn’t exist/, 'a disabled field is not judged')
})

test('session confirmations: a reason to cancel, the event untouched, and a warning before an early completion', async () => {
  const { SessionConfirm } = await load('/src/pages/admin/AdminSessions.jsx')
  const confirm = (kind, session = SESSION) => text(inRouter(createElement(SessionConfirm, { kind, session, event: EVENT, name: 'Session 1', onClose: () => {}, onDone: () => {}, onReload: () => {} })))
  const cancel = confirm('cancel')
  assert.match(cancel, /^Cancel Session 1\? The session is cancelled with your reason, and this can’t be undone\. The event itself is not cancelled and keeps its other sessions\. Participants are not notified automatically\./)
  assert.match(cancel, /Reason Required, 1–500 characters\. It is shown publicly with the cancelled session on the event page\./, 'the reason is public text')
  assert.match(cancel, /Cancel session Keep as it is$/)
  const future = { ...SESSION, ends_at: '2099-01-01T00:00:00' }
  assert.match(confirm('complete', future), /This session is scheduled to end at Thu 1 Jan 2099, 05:30 GMT\+5:30 \(Asia\/Kolkata\)\. Confirming marks it completed now\./)
  assert.match(confirm('complete', future), /Participants are not notified automatically\. Mark completed Keep as it is$/)
  const past = { ...SESSION, ends_at: '2020-01-01T00:00:00' }
  assert.doesNotMatch(confirm('complete', past), /scheduled to end/)
  for (const html of [cancel, confirm('complete', future)]) assert.doesNotMatch(html, /notif(y|ied) (participants|them)|will be (told|emailed)/i)
})

test('the session form: the zone beside each time, the event’s mode fixed, a finished session’s times read-only', async () => {
  const { SessionForm } = await load('/src/pages/admin/AdminSessionForm.jsx')
  const form = props => inRouter(createElement(SessionForm, { event: EVENT, onSaved: () => {}, ...props }))
  const create = form()
  assert.equal(create.match(/Time in <span class="ws-admin-zone">Asia\/Kolkata<\/span>/g).length, 2)
  assert.match(create.match(/<select[^>]*name="delivery_mode"[^>]*>/)[0], /disabled=""/)
  assert.doesNotMatch(create, /name="venue_name"/, 'no venue for an online session')
  assert.doesNotMatch(create, /name="timezone"/, 'no session timezone override editor')
  assert.match(create, /<button type="submit" class="ws-button" aria-busy="false">Add session<\/button>/)
  const hybrid = form({ event: { ...EVENT, delivery_mode: 'hybrid' } })
  assert.doesNotMatch(hybrid.match(/<select[^>]*name="delivery_mode"[^>]*>/)[0], /disabled/)
  const completed = form({ session: { ...SESSION, status: 'completed' } })
  for (const name of ['starts_at', 'ends_at']) assert.match(completed.match(new RegExp(`<input[^>]*name="${name}"[^>]*>`))[0], /disabled=""/, name)
  assert.match(text(completed), /A completed session can’t be rescheduled\./)
  const own = form({ session: { ...SESSION, timezone: 'Europe/London' } })
  assert.match(text(own), /This session has its own timezone, Europe\/London: its times are entered in it\./)
  assert.match(own, /Time in <span class="ws-admin-zone">Europe\/London<\/span>/)
})

test('a stored zone this browser does not know: times stated in UTC, kept as stored, never blank inputs or guesses', async () => {
  const rules = await load('/src/components/admin/adminSessions.js')
  const { resolveWallTime } = await time()
  const unknown = { ...SESSION, timezone: 'Mars/Base' }
  assert.equal(rules.entryZoneKnown(unknown, EVENT), false)
  assert.equal(rules.entryZoneKnown(SESSION, { ...EVENT, timezone: 'Mars/Base' }), false, 'an unknown event zone too')
  assert.equal(rules.sessionWhen(unknown, EVENT), 'Wed 21 Oct 2026, 04:30 UTC – Wed 21 Oct 2026, 06:30 UTC', 'labelled UTC, not the unknown zone')
  assert.equal(resolveWallTime('2026-10-21T10:00', 'Mars/Base').kind, 'invalid-zone')

  // Metadata can still be edited; the times are never sent, whatever the fields hold.
  const form = rules.sessionFormFromSession(unknown, EVENT)
  assert.deepEqual([form.starts, form.ends], ['', ''])
  assert.deepEqual(rules.validateSessionForm({ ...form, title: 'Renamed' }, { event: EVENT, zone: 'Mars/Base', timesFixed: true }), {})
  assert.deepEqual(rules.sessionUpdateBody(unknown, EVENT, { ...form, title: 'Renamed' }), { title: 'Renamed' })
  assert.deepEqual(rules.sessionUpdateBody(unknown, EVENT, { ...form, starts: '2026-10-21T10:00', ends: '2026-10-21T11:00' }), {})

  const { SessionForm } = await load('/src/pages/admin/AdminSessionForm.jsx')
  const html = inRouter(createElement(SessionForm, { event: EVENT, session: unknown, onSaved: () => {} }))
  assert.doesNotMatch(html, /name="starts_at"|name="ends_at"|datetime-local/, 'no time inputs at all')
  assert.match(text(html), /This session’s timezone, Mars\/Base, isn’t one this browser knows, so its times can’t be shown or changed here: they are kept exactly as stored, and nothing is guessed\. Its other details can still be edited\./)
  assert.match(text(html), /Starts Stored as Wed 21 Oct 2026, 04:30 UTC\. Kept as it is\. Ends Stored as Wed 21 Oct 2026, 06:30 UTC\. Kept as it is\./)
  assert.doesNotMatch(text(html), /This session has its own timezone/)
  assert.match(html, /name="title"/, 'metadata stays editable')

  const { SessionConfirm } = await load('/src/pages/admin/AdminSessions.jsx')
  const early = text(inRouter(createElement(SessionConfirm, { kind: 'complete', session: { ...unknown, ends_at: '2099-01-01T00:00:00' }, event: EVENT, name: 'S', onClose: () => {}, onDone: () => {}, onReload: () => {} })))
  assert.match(early, /scheduled to end at Thu 1 Jan 2099, 00:00 UTC\. Confirming/)
  assert.doesNotMatch(early, /Mars\/Base\)/)
})

test('an event whose stored zone this browser does not know: the window is stated in UTC and never sent', async () => {
  const { formFromEvent, updateBody, validateForm, windowLocked } = await load('/src/components/admin/adminEvents.js')
  const unknown = { ...EVENT, timezone: 'Mars/Base' }
  const form = formFromEvent(unknown)
  assert.equal(windowLocked(unknown, form), true)
  assert.deepEqual(validateForm(form, { lockWindow: true }), {})
  assert.deepEqual(updateBody(unknown, { ...form, title: 'Renamed' }), { title: 'Renamed' })
  assert.deepEqual(updateBody(unknown, { ...form, opens: '2026-10-21T10:00' }), {}, 'never a window guessed from an unknown zone')
  const { EventForm } = await load('/src/pages/admin/AdminEventForm.jsx')
  const html = inRouter(createElement(EventForm, { event: unknown, onSaved: () => {}, supportedZones: [] }))
  assert.doesNotMatch(html, /name="registration_opens_at"|name="registration_closes_at"/)
  assert.match(text(html), /This event’s timezone, Mars\/Base, isn’t one this browser knows, so the window can’t be shown or changed here: it is kept exactly as stored\./)
  assert.match(text(html), /Registration opens Stored as Tue 20 Oct 2026, 04:30 UTC\. Kept as it is\. Registration closes Not set\. Kept as it is\./)
})
