import { instantLabel } from '../academy/eventDetail.js'
import { fieldInstant, isZone, wallTimeOf } from './eventTime.js'

// The Academy admin console's event rules (Milestone B-1, Issue #106): the
// form's values, the request bodies, client checks that mirror the backend's
// schema (app/schemas/academy.py EventCreate / EventUpdate) and the meaning
// of its refusals. The backend stays authoritative; these checks only give
// earlier feedback. The registration window (B-2a) is entered as wall-clock
// time in the event's zone (eventTime.js) and sent only when it changed.

export const EVENT_TYPES = [
  ['open_session', 'Open session'],
  ['workshop', 'Workshop'],
  ['weekend_bootcamp', 'Weekend bootcamp'],
  ['intensive_bootcamp', 'Intensive bootcamp'],
  ['other_programme', 'Other programme'],
]
export const DELIVERY_MODES = [['online', 'Online'], ['physical', 'In person'], ['hybrid', 'Online and in person']]
export const STATUS_LABELS = { draft: 'Draft', published: 'Published', cancelled: 'Cancelled', completed: 'Completed' }
export const EDITABLE_STATUSES = ['draft', 'published']
// §7.4: fixed once the event is published (PUBLISHED_IMMUTABLE_EVENT_FIELDS).
export const PUBLISHED_FIXED = ['slug', 'timezone']
export const COVERAGE = 'academy_participation'
export const DEFAULT_TIMEZONE = 'Asia/Kolkata'
// Always offered, whatever the runtime's zone list says: Node 22's ICU lists
// Asia/Calcutta but not Asia/Kolkata, and omits UTC.
export const REQUIRED_TIMEZONES = [DEFAULT_TIMEZONE, 'UTC']

const label = (pairs, value) => pairs.find(([key]) => key === value)?.[1] ?? value
export const eventTypeName = type => label(EVENT_TYPES, type)
export const deliveryName = mode => label(DELIVERY_MODES, mode)
export const statusName = status => STATUS_LABELS[status] ?? status
export const isEditable = event => EDITABLE_STATUSES.includes(event?.status)

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
export const isEventId = value => typeof value === 'string' && UUID.test(value)

// The timezone choices: the runtime's list, the required zones and the stored
// value, de-duplicated by exact string and sorted. Nothing is canonicalized,
// so an alias and its canonical name are two choices and a stored value is
// offered exactly as stored.
export function timezoneOptions({ stored, supported = runtimeZones() } = {}) {
  const zones = new Set([...supported, ...REQUIRED_TIMEZONES])
  if (typeof stored === 'string' && stored) zones.add(stored)
  return [...zones].sort()
}

function runtimeZones() {
  try {
    return typeof Intl.supportedValuesOf === 'function' ? Intl.supportedValuesOf('timeZone') : []
  } catch {
    return []
  }
}

// --- The form ----------------------------------------------------------------------------------

// Form values are strings and booleans; capacity '' is unlimited.
export function emptyForm() {
  return {
    slug: '', title: '', summary: '', description: '', event_type: '', delivery_mode: '',
    timezone: DEFAULT_TIMEZONE, capacity: '', waitlist_enabled: false, covered: false,
    opens: '', opensChoice: '', closes: '', closesChoice: '',
  }
}

export function formFromEvent(event) {
  return {
    slug: event.slug ?? '',
    title: event.title ?? '',
    summary: event.summary ?? '',
    description: event.description ?? '',
    event_type: event.event_type ?? '',
    delivery_mode: event.delivery_mode ?? '',
    timezone: event.timezone ?? '',
    capacity: event.capacity == null ? '' : String(event.capacity),
    waitlist_enabled: Boolean(event.waitlist_enabled),
    covered: event.participation_policy === COVERAGE,
    opens: wallTimeOf(event.registration_opens_at, event.timezone),
    opensChoice: '',
    closes: wallTimeOf(event.registration_closes_at, event.timezone),
    closesChoice: '',
  }
}

// The registration window's bounds as instants in the form's zone:
// { opens, closes } each { iso, epochMs } | { empty } | { error }.
export function windowInstants(form) {
  return {
    opens: fieldInstant(form.opens, form.timezone, form.opensChoice),
    closes: fieldInstant(form.closes, form.timezone, form.closesChoice),
  }
}

// On an edit, the window is read in the event's stored zone: while the form
// changes the timezone, the window cannot be edited in the same save, and
// it cannot be edited at all in a stored zone this browser does not know.
export const windowLocked = (event, form) => Boolean(event) && (form.timezone !== event.timezone || !isZone(event.timezone))

// Coverage exists only on an online event (§9.9.2), so it is off whenever
// the mode is not online.
export const coverageAllowed = form => form.delivery_mode === 'online'

const SLUG = /^[a-z0-9]+(?:-[a-z0-9]+)*$/
const MAX_CAPACITY = 2147483647 // the database integer

// Field errors in words, keyed like the request body ({} when valid).
export function validateForm(form, { fixed = [], lockWindow = false } = {}) {
  const errors = {}
  const slug = form.slug.trim()
  if (!fixed.includes('slug')) {
    if (!slug) errors.slug = 'Enter a slug.'
    else if (slug.length > 200) errors.slug = 'Use 200 characters or fewer.'
    else if (!SLUG.test(slug)) errors.slug = 'Use lowercase letters and digits, with single hyphens between words.'
  }
  const title = form.title.trim()
  if (!title) errors.title = 'Enter a title.'
  else if (title.length > 200) errors.title = 'Use 200 characters or fewer.'
  if (form.summary.trim().length > 500) errors.summary = 'Use 500 characters or fewer.'
  if (form.description.trim().length > 20000) errors.description = 'Use 20,000 characters or fewer.'
  if (!EVENT_TYPES.some(([key]) => key === form.event_type)) errors.event_type = 'Choose an event type.'
  if (!DELIVERY_MODES.some(([key]) => key === form.delivery_mode)) errors.delivery_mode = 'Choose how the event is delivered.'
  if (!fixed.includes('timezone') && (!form.timezone || form.timezone.length > 64)) errors.timezone = 'Choose a timezone.'
  const capacity = form.capacity.trim()
  if (capacity && (!/^\d+$/.test(capacity) || Number(capacity) < 1 || Number(capacity) > MAX_CAPACITY)) {
    errors.capacity = 'Enter a whole number of places, at least 1, or leave it empty for unlimited.'
  }
  if (form.covered && !coverageAllowed(form)) errors.participation_policy = 'Coverage is available for online events only.'
  if (lockWindow) return errors
  const { opens, closes } = windowInstants(form)
  if (opens.error) errors.registration_opens_at = opens.error
  if (closes.error) errors.registration_closes_at = closes.error
  if (opens.epochMs != null && closes.epochMs != null && closes.epochMs <= opens.epochMs) {
    errors.registration_closes_at = 'Registration must close after it opens.'
  }
  return errors
}

const optional = text => (text.trim() ? text.trim() : null)

// The body in the backend's own terms. Text is trimmed as the backend trims
// it, so comparing with a loaded event is exact.
function fields(form) {
  return {
    slug: form.slug.trim(),
    title: form.title.trim(),
    summary: optional(form.summary),
    description: optional(form.description),
    event_type: form.event_type,
    delivery_mode: form.delivery_mode,
    timezone: form.timezone,
    capacity: form.capacity.trim() ? Number(form.capacity.trim()) : null,
    waitlist_enabled: form.waitlist_enabled,
    participation_policy: form.covered && coverageAllowed(form) ? COVERAGE : null,
  }
}

// EventCreate: every field; a window bound only when one is entered.
export function createBody(form) {
  const body = fields(form)
  const { opens, closes } = windowInstants(form)
  if (opens.iso) body.registration_opens_at = opens.iso
  if (closes.iso) body.registration_closes_at = closes.iso
  return body
}

// EventUpdate: only the fields that differ from the loaded event, and never
// a field fixed by its status, so an untouched stored value (an unusual
// timezone spelling included) is never rewritten. {} means nothing changed.
export function updateBody(event, form) {
  const next = fields(form)
  const current = fields(formFromEvent(event)) // the event, normalized the same way
  const fixed = fixedFields(event)
  const changes = {}
  for (const [name, value] of Object.entries(next)) {
    if (!fixed.includes(name) && current[name] !== value) changes[name] = value
  }
  // A window bound is sent only when its field changed: the new instant, or
  // an explicit null when a stored bound is cleared.
  const original = formFromEvent(event)
  if (windowLocked(event, form)) return changes
  const window = windowInstants(form)
  for (const [field, name] of [['opens', 'registration_opens_at'], ['closes', 'registration_closes_at']]) {
    if (form[field] === original[field] && !form[`${field}Choice`]) continue
    changes[name] = window[field].iso ?? null
  }
  return changes
}

export const fixedFields = event => (event?.status === 'published' ? PUBLISHED_FIXED : [])

// --- Refusals ----------------------------------------------------------------------------------

// What an admin API failure means, by HTTP status and the stable detail.code
// only (never the message text). Kinds: session-ended, forbidden,
// origin-rejected, not-found, duplicate-slug, not-editable, invalid-settings,
// event-not-publishable, event-transition, session-not-editable,
// session-transition, session-settings,
// invalid-cancellation, fields, unreachable, failed.
export function adminFailure(error) {
  const { status, code } = error ?? {}
  if (status === 401 && code === 'authentication_required') return 'session-ended'
  if (status === 403 && code === 'forbidden') return 'forbidden'
  if (status === 403 && code === 'request_origin_rejected') return 'origin-rejected'
  if (status === 404 && (code === 'academy_event_not_found' || code === 'academy_session_not_found')) return 'not-found'
  if (status === 409 && code === 'academy_duplicate_slug') return 'duplicate-slug'
  if (status === 409 && code === 'academy_event_not_editable') return 'not-editable'
  if (status === 409 && code === 'academy_event_not_publishable') return 'event-not-publishable'
  if (status === 409 && code === 'academy_invalid_event_transition') return 'event-transition'
  if (status === 409 && code === 'academy_session_not_editable') return 'session-not-editable'
  if (status === 409 && code === 'academy_invalid_session_transition') return 'session-transition'
  if (status === 422 && code === 'academy_invalid_event_settings') return 'invalid-settings'
  if (status === 422 && code === 'academy_invalid_session_settings') return 'session-settings'
  if (status === 422 && code === 'academy_invalid_cancellation') return 'invalid-cancellation'
  if (status === 422 && error.fields && Object.keys(error.fields).length) return 'fields'
  if (status === 0 || status >= 500) return 'unreachable'
  return 'failed'
}

export const SAVE_MESSAGES = {
  'origin-rejected': 'This change couldn’t be sent. Reload the page and try again. Nothing was saved.',
  'duplicate-slug': 'Another event already uses this slug. Choose a different one.',
  'not-editable': 'This event can’t be changed this way any more: it may have been published, gained registrations, or ended since you opened it. Nothing was saved. Reload the event to see its current state.',
  'invalid-settings': 'These settings aren’t accepted for this event: check the capacity (not below the confirmed registrations), that coverage is used only for an online event, and that registration closes after it opens. Nothing was saved.',
  'session-not-editable': 'This session can’t be changed this way: a cancelled session is read-only, and a session can be rescheduled only while it is scheduled and before attendance is recorded. Nothing was saved. Reload to see its current state.',
  'session-transition': 'This session is no longer scheduled, so it can’t be completed or cancelled. Nothing was changed. Reload to see its current state.',
  'session-settings': 'These session details aren’t accepted: the end must be after the start, the delivery must fit the event’s, and an in-person or hybrid session needs a venue name and address. Nothing was saved.',
  'invalid-cancellation': 'Enter a reason for the cancellation (up to 500 characters). Nothing was changed.',
  fields: 'Some details need correcting. Nothing was saved.',
  unreachable: 'WOLVSTREET could not be reached, or did not answer, so the outcome is unknown: the change may or may not have been saved. Reload to check before trying again.',
  failed: 'The change was not accepted. Nothing was saved.',
}

// --- Read-only facts ----------------------------------------------------------------------------

export const capacityName = event => (event.capacity == null ? 'Unlimited' : `${event.capacity} places`)
export const coverageName = event => (event.participation_policy === COVERAGE ? 'Covered by the Academy participation policy' : 'Not covered')

// The registration window as the backend applies it (BR-20): a missing
// opening is the publication time; a missing closing is the start of the
// first session that is not cancelled.
export function windowOpens(event) {
  if (event.registration_opens_at) return instantLabel(event.registration_opens_at, event.timezone)
  return event.published_at ? `At publication (${instantLabel(event.published_at, event.timezone)})` : 'At publication'
}

export function windowCloses(event) {
  return event.registration_closes_at ? instantLabel(event.registration_closes_at, event.timezone) : 'When the first session starts'
}

export const createdName = event => instantLabel(event.created_at, event.timezone)
