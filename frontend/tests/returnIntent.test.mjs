import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  createIntentStore, INTENT_KINDS, INTENT_LIFETIME_MS, intentDestination, parseIntentEntry, STORAGE_KEY, stripIntentEntry,
} from '../src/intent/returnIntent.js'
import { HOME_PATH, signedInDestination } from '../src/session/destinations.js'
import { sessionFromError } from '../src/session/sessionModel.js'

// Issue #98 slice C: the D-18 return-intent module. These tests prove the
// module's rules; they do not prove end-to-end resumption, which needs the
// participant destination (not yet designed or authorized).

const T0 = Date.parse('2026-10-09T10:00:00Z')
const ENTRY = '?intent=academy.event.register&slug=risk-weekend'

// An in-memory Storage; `fail` makes every call throw, as blocked storage does.
function memoryStorage() {
  const items = new Map()
  return {
    items,
    fail: false,
    getItem(key) { if (this.fail) throw new Error('blocked'); return items.has(key) ? items.get(key) : null },
    setItem(key, value) { if (this.fail) throw new Error('blocked'); items.set(key, String(value)) },
    removeItem(key) { if (this.fail) throw new Error('blocked'); items.delete(key) },
  }
}

function setup(start = T0) {
  const storage = memoryStorage()
  const clock = { now: start }
  const store = createIntentStore({ storage, now: () => clock.now })
  const raw = () => storage.items.get(STORAGE_KEY)
  return { storage, clock, store, raw }
}

test('1. a valid entry parses to exactly the registered kind and its slug', () => {
  assert.deepEqual(Object.keys(INTENT_KINDS), ['academy.event.register'], 'registry v1 has one kind')
  assert.deepEqual(parseIntentEntry(ENTRY), { present: true, intent: { kind: 'academy.event.register', params: { slug: 'risk-weekend' } } })
  for (const slug of ['a', '0', 'a-b-c', 'x'.repeat(100), '--']) {
    assert.ok(parseIntentEntry(`?intent=academy.event.register&slug=${slug}`).intent, slug)
  }
  const { store, raw } = setup()
  assert.equal(store.enter(ENTRY), true)
  assert.deepEqual(JSON.parse(raw()), { v: 1, kind: 'academy.event.register', params: { slug: 'risk-weekend' }, created_at: T0 })
  assert.deepEqual(store.read(), { kind: 'academy.event.register', params: { slug: 'risk-weekend' }, createdAt: T0 })
})

test('2. malformed, unknown, missing and unrelated parameters', () => {
  const invalid = [
    '?intent=academy.event.register', // missing slug
    '?intent=academy.event.register&slug=', // empty
    '?intent=academy.event.register&slug=Risk', // upper case
    '?intent=academy.event.register&slug=risk_weekend',
    '?intent=academy.event.register&slug=risk%20weekend',
    '?intent=academy.event.register&slug=risk%2Fweekend',
    '?intent=academy.event.register&slug=../admin',
    `?intent=academy.event.register&slug=${'x'.repeat(101)}`,
    '?intent=academy.event.register&slug=a&slug=b', // repeated: never guessed between
    '?intent=academy.event.register&intent=academy.event.register&slug=a',
    '?intent=', '?intent=Academy.Event.Register&slug=a', '?intent=lab.apply&slug=a', '?intent=__proto__&slug=a', '?intent=constructor&slug=a',
  ]
  for (const search of invalid) assert.deepEqual(parseIntentEntry(search), { present: true, intent: null }, search)
  for (const search of ['', '?', '?slug=risk-weekend', '?utm_source=mail', '#token=abc', '?next=/account']) {
    assert.deepEqual(parseIntentEntry(search), { present: false, intent: null }, `${search}: no intent parameter`)
  }
  for (const search of [null, undefined, 42, {}]) assert.deepEqual(parseIntentEntry(search), { present: false, intent: null })
  // Unrelated parameters do not spoil a valid entry, and survive stripping.
  assert.ok(parseIntentEntry(`${ENTRY}&utm_source=mail`).intent)
  assert.equal(stripIntentEntry(`?utm_source=mail&intent=academy.event.register&slug=x&ref=2`), '?utm_source=mail&ref=2')
  assert.equal(stripIntentEntry(ENTRY), '')
  assert.equal(stripIntentEntry('?intent=bogus'), '', 'invalid intent parameters are removed too')
})

test('3. a malformed or unknown entry never overwrites a valid record', () => {
  const { store, raw } = setup()
  store.enter(ENTRY)
  const before = raw()
  for (const search of ['?intent=academy.event.register&slug=BAD', '?intent=unknown.kind&slug=a', '?intent=academy.event.register', '?intent=']) {
    assert.equal(store.enter(search), false, search)
    assert.equal(raw(), before, search)
  }
  assert.equal(store.read().params.slug, 'risk-weekend')
})

test('4. a valid new entry replaces the previous one, with a new creation time', () => {
  const { store, clock } = setup()
  store.enter(ENTRY)
  clock.now += 10 * 60 * 1000
  assert.equal(store.enter('?intent=academy.event.register&slug=options-basics'), true)
  assert.deepEqual(store.read(), { kind: 'academy.event.register', params: { slug: 'options-basics' }, createdAt: T0 + 10 * 60 * 1000 })
})

test('5. expiry is exactly 60 minutes after created_at, and reading never extends it', () => {
  const { store, clock, raw } = setup()
  store.enter(ENTRY)
  const stored = raw()
  for (const minutes of [0, 1, 30, 59]) {
    clock.now = T0 + minutes * 60 * 1000
    assert.ok(store.read(), `${minutes} min`)
    assert.equal(raw(), stored, 'a read does not rewrite the record')
  }
  clock.now = T0 + INTENT_LIFETIME_MS - 1
  assert.ok(store.read(), 'valid until the last millisecond')
  clock.now = T0 + INTENT_LIFETIME_MS
  assert.equal(store.read(), null, 'expired at exactly 60 minutes')
  assert.equal(raw(), undefined, 'and deleted')
})

test('6. cleared on consumption, invalid or expired read, visible cancellation and confirmed sign-out', () => {
  let { store, raw } = setup()
  store.enter(ENTRY)
  assert.equal(store.consume().params.slug, 'risk-weekend')
  assert.equal(raw(), undefined)
  assert.equal(store.consume(), null, 'consumed once')

  ;({ store, raw } = setup())
  store.enter(ENTRY)
  store.cancel()
  assert.equal(raw(), undefined, 'visible cancellation')

  const tampered = [
    'not json', 'null', '[]', '"x"',
    JSON.stringify({ v: 2, kind: 'academy.event.register', params: { slug: 'a' }, created_at: T0 }),
    JSON.stringify({ v: 1, kind: 'unknown', params: { slug: 'a' }, created_at: T0 }),
    JSON.stringify({ v: 1, kind: 'academy.event.register', params: { slug: 'BAD' }, created_at: T0 }),
    JSON.stringify({ v: 1, kind: 'academy.event.register', params: { slug: 'a', next: '/admin' }, created_at: T0 }),
    JSON.stringify({ v: 1, kind: 'academy.event.register', params: { slug: 'a' }, created_at: T0, email: 'a@example.com' }),
    JSON.stringify({ v: 1, kind: 'academy.event.register', params: { slug: 'a' }, created_at: String(T0) }),
    JSON.stringify({ v: 1, kind: 'academy.event.register', params: { slug: 'a' }, created_at: T0 + 1 }), // in the future
    JSON.stringify({ v: 1, kind: 'academy.event.register', params: { slug: 'a' } }),
  ]
  for (const value of tampered) {
    const { storage, store: fresh } = setup()
    storage.items.set(STORAGE_KEY, value)
    assert.equal(fresh.read(), null, value)
    assert.equal(storage.items.has(STORAGE_KEY), false, `${value}: deleted when read`)
  }
})

test('6b. the session seam: only a proven sign-out clears the intent', async () => {
  // SessionProvider.signOut calls intents.clear() on SIGNED_OUT and on an
  // ambiguous failure that /auth/me settles as anonymous; on REFUSED, or when
  // /auth/me still answers 200, it does not. The provider is exercised in a
  // real browser by e2e/intent.spec.js; here the source states the seam.
  const { readFile } = await import('node:fs/promises')
  const source = await readFile(new URL('../src/session/SessionProvider.jsx', import.meta.url), 'utf8')
  const signOut = source.slice(source.indexOf('const signOut = useCallback'), source.indexOf('const value = useMemo'))
  assert.equal(signOut.match(/intents\.clear\(\)/g)?.length, 2, 'cleared in exactly two places')
  assert.ok(signOut.indexOf('if (outcome === REFUSED) return outcome') < signOut.indexOf('intents.clear()'), 'a refusal returns first')
  assert.match(signOut, /if \(next\?\.status !== ANONYMOUS\) return[^\n]*\n\s*intents\.clear\(\)/, 'ambiguous: only once settled anonymous')
})

test('7. ordinary navigation and an ordinary 401 preserve the record', () => {
  const { store, raw } = setup()
  store.enter(ENTRY)
  const before = raw()
  for (const search of ['', '?page=2', '?slug=other', '?utm_source=mail']) assert.equal(store.enter(search), false, search)
  assert.equal(raw(), before)
  // A 401 changes the session view only; nothing in the intent module reacts to it.
  assert.equal(sessionFromError({ status: 401, code: 'authentication_required' }).status, 'anonymous')
  assert.equal(raw(), before)
  assert.ok(store.read())
})

test('8. the verification link, opened in another tab, neither overwrites nor destroys the intent', () => {
  // Two tabs share one localStorage: two stores over the same storage.
  const storage = memoryStorage()
  const now = () => T0
  const original = createIntentStore({ storage, now })
  const verificationTab = createIntentStore({ storage, now })
  original.enter(ENTRY)
  const before = storage.items.get(STORAGE_KEY)
  for (const search of ['', '#token=abc.def', '?token=abc']) verificationTab.enter(search)
  assert.equal(parseIntentEntry('').present, false, 'the verification link carries no intent')
  assert.equal(storage.items.get(STORAGE_KEY), before)
  assert.equal(original.read().params.slug, 'risk-weekend')
})

test('9. no path, URL or unsupported kind becomes a destination', () => {
  assert.equal(intentDestination({ kind: 'academy.event.register', params: { slug: 'risk-weekend' } }), null, 'its destination does not exist yet (R2)')
  for (const intent of [
    null, undefined, {}, { kind: 'lab.apply', params: {} }, { kind: 'academy.event.register', params: { slug: '//evil.example' } },
    { kind: 'academy.event.register', params: { slug: 'a', destination: '/admin' } }, { kind: '/admin', params: {} }, { kind: 'https://evil.example', params: {} },
  ]) assert.equal(intentDestination(intent), null, JSON.stringify(intent))
  for (const search of ['?intent=/admin', '?intent=https://evil.example', '?intent=academy.event.register&slug=https://evil.example', '?next=https://evil.example', '?return_to=/admin']) {
    assert.equal(parseIntentEntry(search).intent, null, search)
  }
  // Sign-in leads home while the only kind has no destination, and keeps the intent.
  const { store, raw } = setup()
  store.enter(ENTRY)
  assert.equal(signedInDestination(store), HOME_PATH)
  assert.ok(raw(), 'not consumed by an unavailable destination')
  assert.equal(signedInDestination(setup().store), HOME_PATH)
})

test('10. storage that is missing, blocked or throwing fails safely', () => {
  const { storage, store } = setup()
  store.enter(ENTRY)
  storage.fail = true
  assert.equal(store.read(), null, 'unreadable storage is no intent')
  assert.equal(store.enter(ENTRY), false)
  assert.equal(store.consume(), null)
  assert.doesNotThrow(() => store.clear())
  storage.fail = false
  assert.ok(store.read(), 'a failed clear changed nothing')

  for (const missing of [null, undefined, () => null, () => { throw new Error('SecurityError') }]) {
    const none = createIntentStore({ storage: missing, now: () => T0 })
    assert.equal(none.enter(ENTRY), false)
    assert.equal(none.read(), null)
    assert.doesNotThrow(() => none.cancel())
  }
  // Outside a browser (no globalThis.localStorage) the default store is inert.
  const fallback = createIntentStore()
  assert.equal(fallback.read(), null)
  assert.equal(fallback.enter(ENTRY), false)
})
