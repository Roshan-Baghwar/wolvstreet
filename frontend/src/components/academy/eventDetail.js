import { parseInstant } from '../../api/academy.js'
import { parts, POLICY_UNKNOWN, registrationAvailability, zoneOf } from '../home/eventFormat.js'

// How one public Academy event is stated on its own page. Like the listing,
// every date and time is given in the event's (or session's) own timezone and
// the zone is always named; nothing is converted to the visitor's clock.

// "Asia/Kolkata · GMT+5:30", with the offset that applies at `at` (DST aware).
export function timezoneLabel(timezone, at = new Date()) {
  const zone = zoneOf(timezone)
  const offset = parts(at, zone).timeZoneName
  const name = zone.replace(/_/g, ' ')
  return offset && offset !== name ? `${name} · ${offset}` : name
}

// "Mon 5 Oct 2026, 09:30 GMT+5:30", or '' without a valid instant.
export function instantLabel(value, timezone) {
  const date = parseInstant(value)
  if (!date) return ''
  const s = parts(date, zoneOf(timezone))
  return `${s.weekday} ${s.day} ${s.month} ${s.year}, ${s.hour}:${s.minute} ${s.timeZoneName}`
}

// The registration state and, when one exists, the action it allows, by the
// shared availability rule (registrationAvailability): the backend's own
// fields plus what policy discovery said (`policy`, see eventFormat.js);
// never a seat count or a countdown. Only `upcoming` names a date, and only
// "closed" says registration has ended.
export function registrationState(event, { now = new Date(), policy = POLICY_UNKNOWN } = {}) {
  switch (registrationAvailability(event, { now, policy }).kind) {
    case 'cancelled':
      return { kind: 'cancelled', label: 'Cancelled', note: event.cancellation_reason || 'This event has been cancelled.' }
    case 'past':
      return { kind: 'past', label: 'Event has taken place', note: 'Registration is no longer possible.' }
    case 'full':
      return { kind: 'full', label: 'Full', note: 'All places are taken and there is no waitlist.' }
    case 'waitlist':
      return { kind: 'waitlist', label: 'Full — waitlist open', note: 'All places are taken. The waitlist is open.', action: 'Join waitlist' }
    case 'open':
      return { kind: 'open', label: 'Places available', note: 'Registration is free.', action: 'Register' }
    case 'closed':
      return { kind: 'closed', label: 'Registration closed', note: 'This event is no longer taking registrations.' }
    case 'unavailable':
      return { kind: 'unavailable', label: 'Registration not available', note: 'Registration is not open for this event.' }
    case 'upcoming':
      return { kind: 'upcoming', label: 'Registration not yet open', note: `Registration opens ${instantLabel(event.registration_opens_at, event.timezone)}.` }
    default:
      return { kind: 'pending', label: 'Registration not yet open', note: 'Registration for this event has not opened.' }
  }
}

// Whether policy discovery can change what the page shows: only for a
// covered, published event that is not open yet and has a future opening
// date (the one state that may name a date).
export function needsPolicy(event, now = new Date()) {
  const opens = parseInstant(event?.registration_opens_at)
  return Boolean(event && event.status === 'published' && !event.registration_open && event.participation_policy && opens && opens > now)
}

// Description text as paragraphs: blank lines separate them.
export function paragraphs(text) {
  return typeof text === 'string' ? text.split(/\n\s*\n/).map(block => block.trim()).filter(Boolean) : []
}
