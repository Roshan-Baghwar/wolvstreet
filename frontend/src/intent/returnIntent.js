// D-18 return intent (Layer 1 §10, Issue #98 slice C): what the person was
// doing when the application asked them to authenticate, so that after
// sign-in they can be taken back to it. It is navigation context only: never
// a credential, never proof of identity or permission, and never a URL or
// path. The destination re-checks everything and asks for confirmation; an
// intent never completes an action.
//
// One record per browser, in localStorage under STORAGE_KEY:
//
//   { v: 1, kind, params, created_at }    created_at: ms since the epoch
//
// - Written only by a deliberate intent-bearing entry to the application
//   host, `?intent=<kind>&<params>`. A valid entry replaces the record (last
//   deliberate entry wins). An unknown or malformed one, or a page with no
//   intent parameters, leaves the record untouched, so opening the
//   verification link (which carries no intent) in another tab cannot
//   destroy or substitute it.
// - Expires INTENT_LIFETIME_MS after created_at. Reading never refreshes it.
// - Cleared on consumption, on expiry or invalidity when read, on visible
//   cancellation and on a confirmed sign-out. An ordinary 401 never clears it.
// - Holds no email address or other personal data.
//
// This module is the only place that touches the record. Storage that is
// missing, blocked or throwing is treated as empty: nothing crashes, and a
// value that cannot be validated is never trusted.

export const STORAGE_KEY = 'wolvstreet.intent'
export const INTENT_VERSION = 1
export const INTENT_LIFETIME_MS = 60 * 60 * 1000
export const ENTRY_PARAM = 'intent'

const SLUG = /^[a-z0-9-]{1,100}$/

// The closed registry. Each kind names its parameters with their exact
// validation and the internal destination it maps to, built from the
// validated parameters only. academy.event.register resumes to the Academy
// event-registration destination (Issue #106 Slice D-b, D-1), which re-reads
// the event and asks for an explicit confirmation; resuming never registers.
// Kinds are added only with their flows.
export const INTENT_KINDS = Object.freeze({
  'academy.event.register': Object.freeze({
    params: Object.freeze({ slug: value => typeof value === 'string' && SLUG.test(value) }),
    destination: ({ slug }) => registrationPath(slug),
  }),
})

// The Academy event-registration destination on the application host.
export const REGISTRATION_PATH_PREFIX = '/my-academy/register/'
export function registrationPath(slug) {
  if (typeof slug !== 'string' || !SLUG.test(slug)) throw new Error(`Not an event slug: ${JSON.stringify(slug)}`)
  return `${REGISTRATION_PATH_PREFIX}${slug}`
}

// An intent-bearing entry to the destination for `slug` (a deliberate entry,
// written by the application host's entry hook when it is opened).
export function registrationEntry(slug, path = registrationPath(slug)) {
  return `${path}?${ENTRY_PARAM}=academy.event.register&slug=${slug}`
}

// Whether `slug` is a valid event slug for the registry.
export const isEventSlug = value => typeof value === 'string' && SLUG.test(value)

function validParams(kind, params) {
  const spec = INTENT_KINDS[kind]?.params
  if (!spec || params === null || typeof params !== 'object' || Array.isArray(params)) return false
  const names = Object.keys(params)
  return names.length === Object.keys(spec).length && names.every(name => Object.hasOwn(spec, name) && spec[name](params[name]))
}

function hasKind(kind) {
  return typeof kind === 'string' && Object.hasOwn(INTENT_KINDS, kind)
}

// Reads an entry's query string. Returns { present, intent }: `present` when
// the address carries the intent parameter at all (so the caller removes the
// intent parameters from the address bar, valid or not), `intent` only for a
// valid entry. A repeated parameter is malformed, never guessed between.
export function parseIntentEntry(search) {
  let query
  try {
    query = new URLSearchParams(typeof search === 'string' ? search : '')
  } catch {
    return { present: false, intent: null }
  }
  if (!query.has(ENTRY_PARAM)) return { present: false, intent: null }
  const kinds = query.getAll(ENTRY_PARAM)
  const kind = kinds.length === 1 ? kinds[0] : null
  if (!hasKind(kind)) return { present: true, intent: null }
  const params = {}
  for (const name of Object.keys(INTENT_KINDS[kind].params)) {
    const values = query.getAll(name)
    if (values.length !== 1) return { present: true, intent: null }
    params[name] = values[0]
  }
  return { present: true, intent: validParams(kind, params) ? { kind, params } : null }
}

// The query string without the entry's intent parameters (the `intent`
// parameter and every parameter any registered kind defines); everything else
// is kept in order. '' when nothing is left.
export function stripIntentEntry(search) {
  const query = new URLSearchParams(typeof search === 'string' ? search : '')
  const names = new Set([ENTRY_PARAM, ...Object.values(INTENT_KINDS).flatMap(kind => Object.keys(kind.params))])
  for (const name of names) query.delete(name)
  const rest = query.toString()
  return rest ? `?${rest}` : ''
}

// A stored record, or null if it is not exactly a current, valid record.
function validRecord(value, now) {
  if (value === null || typeof value !== 'object' || Array.isArray(value)) return null
  const keys = Object.keys(value).sort().join(',')
  if (keys !== 'created_at,kind,params,v' || value.v !== INTENT_VERSION || !hasKind(value.kind)) return null
  if (!validParams(value.kind, value.params)) return null
  const created = value.created_at
  // A creation time in the future would extend the lifetime: never trusted.
  if (!Number.isSafeInteger(created) || created > now) return null
  return value
}

function defaultStorage() {
  try {
    return globalThis.localStorage ?? null
  } catch {
    return null // the getter itself throws when site data is blocked
  }
}

export function createIntentStore({ storage = defaultStorage, now = Date.now } = {}) {
  const resolve = () => (typeof storage === 'function' ? storage() : storage)

  function load() {
    try {
      const raw = resolve()?.getItem(STORAGE_KEY)
      return raw == null ? undefined : JSON.parse(raw)
    } catch {
      return null // unreadable or not JSON: invalid
    }
  }

  function clear() {
    try {
      resolve()?.removeItem(STORAGE_KEY)
    } catch {
      // Nothing more can be done; read() still refuses whatever is there.
    }
  }

  // The current intent, { kind, params, createdAt }, or null. An expired or
  // invalid record is deleted. Reading never changes created_at.
  function read() {
    const stored = load()
    if (stored === undefined) return null
    const at = now()
    const record = validRecord(stored, at)
    if (!record || at - record.created_at >= INTENT_LIFETIME_MS) {
      clear()
      return null
    }
    return { kind: record.kind, params: { ...record.params }, createdAt: record.created_at }
  }

  // A deliberate entry. Writes only a valid intent, replacing any record;
  // returns whether it wrote. Everything else leaves the record untouched.
  function enter(search) {
    const { intent } = parseIntentEntry(search)
    if (!intent) return false
    const record = { v: INTENT_VERSION, kind: intent.kind, params: intent.params, created_at: now() }
    try {
      const target = resolve()
      if (!target) return false
      target.setItem(STORAGE_KEY, JSON.stringify(record))
      return true
    } catch {
      return false // quota, blocked storage: the entry is simply not remembered
    }
  }

  // For the destination, once it renders: the intent, cleared.
  function consume() {
    const intent = read()
    if (intent) clear()
    return intent
  }

  return { read, enter, consume, clear, cancel: clear }
}

// Where an intent leads, from the registry only: an internal path, or null
// when its kind has no destination yet. The intent's own data is used only as
// validated parameters, never as a location.
export function intentDestination(intent) {
  if (!intent || !hasKind(intent.kind) || !validParams(intent.kind, intent.params)) return null
  const destination = INTENT_KINDS[intent.kind].destination
  return destination ? destination(intent.params) : null
}

// The browser's one store. Tests create their own with createIntentStore().
export const returnIntent = createIntentStore()
