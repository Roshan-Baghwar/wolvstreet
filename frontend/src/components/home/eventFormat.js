import { parseInstant } from '../../api/academy.js'

// How a public Academy event is stated on the homepage. Dates and times are
// given in the event's own timezone, and the zone is always named.

const EVENT_TYPES = {
  open_session: 'Open session',
  workshop: 'Workshop',
  weekend_bootcamp: 'Weekend bootcamp',
  intensive_bootcamp: 'Intensive bootcamp',
  other_programme: 'Academy event',
}

const DELIVERY = { online: 'Online', physical: 'In person', hybrid: 'Online and in person' }

export const eventTypeLabel = type => EVENT_TYPES[type] || 'Academy event'
export const deliveryLabel = mode => DELIVERY[mode] || ''

export function zoneOf(timezone) {
  try {
    new Intl.DateTimeFormat('en-GB', { timeZone: timezone })
    return timezone
  } catch {
    return 'UTC'
  }
}

export function parts(date, timeZone) {
  const values = {}
  const format = new Intl.DateTimeFormat('en-GB', {
    timeZone, weekday: 'short', day: 'numeric', month: 'short', year: 'numeric',
    hour: '2-digit', minute: '2-digit', hourCycle: 'h23', timeZoneName: 'short',
  })
  for (const { type, value } of format.formatToParts(date)) values[type] = value
  return values
}

// { weekday, day, month, date, time, iso } for a list row, or null without a schedule.
export function eventWhen(event) {
  const start = parseInstant(event?.starts_at)
  if (!start) return null
  const zone = zoneOf(event.timezone)
  const end = parseInstant(event.ends_at)
  const s = parts(start, zone)
  const e = end ? parts(end, zone) : null
  const sameDay = !e || (s.day === e.day && s.month === e.month && s.year === e.year)

  let date = `${s.weekday} ${s.day} ${s.month} ${s.year}`
  if (!sameDay) {
    date = s.year !== e.year ? `${s.day} ${s.month} ${s.year} – ${e.day} ${e.month} ${e.year}`
      : s.month !== e.month ? `${s.day} ${s.month} – ${e.day} ${e.month} ${e.year}`
        : `${s.day}–${e.day} ${s.month} ${s.year}`
  }
  const time = sameDay && e ? `${s.hour}:${s.minute}–${e.hour}:${e.minute} ${s.timeZoneName}`
    : `${sameDay ? '' : 'Starts '}${s.hour}:${s.minute} ${s.timeZoneName}`
  return { weekday: s.weekday, day: s.day, month: s.month, date, time, iso: start.toISOString() }
}

// What the participation policy's discovery said (Academy spec §9.9.4), as
// availability needs it: 'published' (200), 'unpublished' (503) or 'unknown'
// (not asked, loading or failed). Only 'published' lets an opening date be
// shown: without a published version an event does not open on its date.
export const POLICY_PUBLISHED = 'published'
export const POLICY_UNPUBLISHED = 'unpublished'
export const POLICY_UNKNOWN = 'unknown'

// The one availability rule behind the event page and the listing, from the
// backend's own fields. Since OQ-4 Slice C, registration_open is false for
// several reasons the response does not name (no published policy version,
// an uncovered event, outside the window), so "closed" is said only when the
// window has ended: registration_closes_at, or by default the first session's
// start (BR-20). An uncovered event (participation_policy null) is "not
// available", never promised a date. Kinds: cancelled, past, open, waitlist,
// full, closed, unavailable, upcoming (with `opens`), pending.
export function registrationAvailability(event, { now = new Date(), policy = POLICY_UNKNOWN } = {}) {
  if (event?.status === 'cancelled') return { kind: 'cancelled' }
  const end = parseInstant(event?.ends_at) || parseInstant(event?.starts_at)
  if (event?.status === 'completed' || (end && end <= now)) return { kind: 'past' }
  if (event?.registration_open) {
    if (event.capacity_state === 'waitlist') return { kind: 'waitlist' }
    if (event.capacity_state === 'full') return { kind: 'full' }
    return { kind: 'open' }
  }
  const closes = parseInstant(event?.registration_closes_at) || parseInstant(event?.starts_at)
  if (closes && closes <= now) return { kind: 'closed' }
  if (!event?.participation_policy) return { kind: 'unavailable' }
  const opens = parseInstant(event?.registration_opens_at)
  if (opens && opens > now && policy === POLICY_PUBLISHED) return { kind: 'upcoming', opens }
  return { kind: 'pending' }
}

const LISTING_LABELS = {
  cancelled: 'Cancelled', past: 'Event has taken place', open: 'Places available', waitlist: 'Full — waitlist open',
  full: 'Full', closed: 'Registration closed', unavailable: 'Registration not available', pending: 'Registration not yet open',
}

// Registration state in plain words; never a countdown or a seat count. The
// listing does not ask for the policy (one request per card would be waste),
// so it never shows an opening date unless told the policy is published.
export function availabilityLabel(event, { now = new Date(), policy = POLICY_UNKNOWN } = {}) {
  const state = registrationAvailability(event, { now, policy })
  if (state.kind === 'upcoming') {
    const s = parts(state.opens, zoneOf(event.timezone))
    return `Registration opens ${s.day} ${s.month}`
  }
  return LISTING_LABELS[state.kind]
}
