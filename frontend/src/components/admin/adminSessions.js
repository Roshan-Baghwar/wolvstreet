import { instantLabel } from '../academy/eventDetail.js'
import { DELIVERY_MODES } from './adminEvents.js'
import { epochOf, fieldInstant, isZone, wallTimeOf } from './eventTime.js'

// The Academy admin console's session rules (Milestone B-2a, Issue #106):
// form values, request bodies and client checks mirroring SessionCreate /
// SessionUpdate (app/schemas/academy.py) and the service's rules
// (academy_events._validate_session): the end after the start, the mode
// fitting the event (only a hybrid event mixes modes), a venue for an
// in-person or hybrid session. Times are wall-clock in the entry zone, the
// session's own timezone or else the event's; B-2a never sets a session's own
// timezone. The backend stays authoritative.

export const SESSION_STATUS = { scheduled: 'Scheduled', completed: 'Completed', cancelled: 'Cancelled' }
export const sessionStatusName = status => SESSION_STATUS[status] ?? status
const VENUE_MODES = ['physical', 'hybrid']
export const needsVenue = mode => VENUE_MODES.includes(mode)

export const entryZone = (session, event) => session?.timezone || event.timezone

// Whether this browser knows the entry zone. A stored zone it does not know
// (the backend accepts any 1–64 character string) cannot be read or entered
// here: its times are shown in UTC, said so, and kept exactly as stored.
export const entryZoneKnown = (session, event) => isZone(entryZone(session, event))

// Modes a session of this event may have: its own, or any for a hybrid event.
export const sessionModes = event => (event.delivery_mode === 'hybrid' ? DELIVERY_MODES : DELIVERY_MODES.filter(([mode]) => mode === event.delivery_mode))

// A session's times change only while it is scheduled (§8.3, BR-17); a
// cancelled session is read-only.
export const timesEditable = session => !session || session.status === 'scheduled'
export const sessionEditable = (session, event) => ['draft', 'published'].includes(event.status) && session.status !== 'cancelled'

export function emptySessionForm(event) {
  return {
    title: '', description: '', sequence: '', starts: '', startsChoice: '', ends: '', endsChoice: '',
    delivery_mode: event.delivery_mode === 'hybrid' ? '' : event.delivery_mode,
    venue_name: '', venue_address: '', join_url: '', join_instructions: '',
  }
}

export function sessionFormFromSession(session, event) {
  const zone = entryZone(session, event)
  return {
    title: session.title ?? '',
    description: session.description ?? '',
    sequence: session.sequence == null ? '' : String(session.sequence),
    starts: wallTimeOf(session.starts_at, zone), startsChoice: '',
    ends: wallTimeOf(session.ends_at, zone), endsChoice: '',
    delivery_mode: session.delivery_mode ?? '',
    venue_name: session.venue_name ?? '',
    venue_address: session.venue_address ?? '',
    join_url: session.join_url ?? '',
    join_instructions: session.join_instructions ?? '',
  }
}

export function sessionInstants(form, zone) {
  return {
    starts: fieldInstant(form.starts, zone, form.startsChoice),
    ends: fieldInstant(form.ends, zone, form.endsChoice),
  }
}

const URL_PATTERN = /^https?:\/\/[^\s/?#]+[^\s]*$/i
const INT = /^-?\d+$/
const INT_LIMIT = 2147483647

// Field errors in words, keyed like the request body ({} when valid).
export function validateSessionForm(form, { event, zone, timesFixed = false }) {
  const errors = {}
  if (form.title.trim().length > 200) errors.title = 'Use 200 characters or fewer.'
  if (form.description.trim().length > 20000) errors.description = 'Use 20,000 characters or fewer.'
  const sequence = form.sequence.trim()
  if (sequence && (!INT.test(sequence) || Math.abs(Number(sequence)) > INT_LIMIT)) errors.sequence = 'Enter a whole number, or leave it empty.'
  if (!timesFixed) {
    const { starts, ends } = sessionInstants(form, zone)
    if (starts.empty) errors.starts_at = 'Enter when the session starts.'
    else if (starts.error) errors.starts_at = starts.error
    if (ends.empty) errors.ends_at = 'Enter when the session ends.'
    else if (ends.error) errors.ends_at = ends.error
    if (starts.epochMs != null && ends.epochMs != null && ends.epochMs <= starts.epochMs) errors.ends_at = 'The session must end after it starts.'
  }
  if (!sessionModes(event).some(([mode]) => mode === form.delivery_mode)) {
    errors.delivery_mode = event.delivery_mode === 'hybrid' ? 'Choose how the session is delivered.' : 'A session has the event’s delivery.'
  }
  if (needsVenue(form.delivery_mode)) {
    if (!form.venue_name.trim()) errors.venue_name = 'An in-person or hybrid session needs a venue name.'
    if (!form.venue_address.trim()) errors.venue_address = 'An in-person or hybrid session needs a venue address.'
  }
  if (form.venue_name.trim().length > 200) errors.venue_name = 'Use 200 characters or fewer.'
  if (form.venue_address.trim().length > 500) errors.venue_address = 'Use 500 characters or fewer.'
  const url = form.join_url.trim()
  if (url && (url.length > 2048 || !URL_PATTERN.test(url))) errors.join_url = 'Enter a full http:// or https:// address.'
  if (form.join_instructions.trim().length > 20000) errors.join_instructions = 'Use 20,000 characters or fewer.'
  return errors
}

const optional = text => (text.trim() ? text.trim() : null)

function textFields(form) {
  return {
    title: optional(form.title),
    description: optional(form.description),
    sequence: form.sequence.trim() ? Number(form.sequence.trim()) : null,
    delivery_mode: form.delivery_mode,
    venue_name: optional(form.venue_name),
    venue_address: optional(form.venue_address),
    join_url: optional(form.join_url),
    join_instructions: optional(form.join_instructions),
  }
}

// SessionCreate: the instants and every field that has a value.
export function sessionCreateBody(form, zone) {
  const { starts, ends } = sessionInstants(form, zone)
  const body = { starts_at: starts.iso, ends_at: ends.iso }
  for (const [name, value] of Object.entries(textFields(form))) if (value !== null) body[name] = value
  return body
}

// SessionUpdate: only what changed. A time is sent only when its field
// changed (a reschedule), so an untouched stored instant is never rewritten.
export function sessionUpdateBody(session, event, form) {
  const zone = entryZone(session, event)
  const original = sessionFormFromSession(session, event)
  const current = textFields(original)
  const changes = {}
  for (const [name, value] of Object.entries(textFields(form))) if (current[name] !== value) changes[name] = value
  if (timesEditable(session) && isZone(zone)) {
    const instants = sessionInstants(form, zone)
    for (const [field, name] of [['starts', 'starts_at'], ['ends', 'ends_at']]) {
      if (form[field] === original[field] && !form[`${field}Choice`]) continue
      if (instants[field].epochMs !== epochOf(session[name])) changes[name] = instants[field].iso
    }
  }
  return changes
}

// "Mon 5 Oct 2026, 09:30 GMT+5:30 – 11:30 GMT+5:30", in the entry zone, or
// in UTC (labelled UTC) when this browser does not know that zone.
export function sessionWhen(session, event) {
  const zone = entryZoneKnown(session, event) ? entryZone(session, event) : 'UTC'
  return `${instantLabel(session.starts_at, zone)} – ${instantLabel(session.ends_at, zone)}`
}

// Whether the session's scheduled end is still ahead (the complete warning).
export const endsInFuture = (session, now = Date.now()) => (epochOf(session.ends_at) ?? 0) > now

export const SESSION_DONE = {
  created: 'Session added.',
  updated: 'Session changes saved.',
  cancelled: 'Session cancelled. The event is unchanged.',
  completed: 'Session marked completed.',
}
