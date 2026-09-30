import { parseInstant } from '../../api/academy.js'
import { parts, zoneOf } from '../home/eventFormat.js'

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

// The registration state and, when one exists, the action it allows. Uses
// only the backend's own derived fields (status, registration_open,
// capacity_state); never a seat count or a countdown.
export function registrationState(event, { now = new Date() } = {}) {
  if (event?.status === 'cancelled') {
    return { kind: 'cancelled', label: 'Cancelled', note: event.cancellation_reason || 'This event has been cancelled.' }
  }
  const end = parseInstant(event?.ends_at) || parseInstant(event?.starts_at)
  if (event?.status === 'completed' || (end && end <= now)) {
    return { kind: 'past', label: 'Event has taken place', note: 'Registration is no longer possible.' }
  }
  if (!event?.registration_open) {
    const opens = parseInstant(event?.registration_opens_at)
    if (opens && opens > now) {
      return { kind: 'upcoming', label: 'Registration not yet open', note: `Registration opens ${instantLabel(event.registration_opens_at, event.timezone)}.` }
    }
    return { kind: 'closed', label: 'Registration closed', note: 'This event is no longer taking registrations.' }
  }
  if (event.capacity_state === 'full') return { kind: 'full', label: 'Full', note: 'All places are taken and there is no waitlist.' }
  if (event.capacity_state === 'waitlist') {
    return { kind: 'waitlist', label: 'Full — waitlist open', note: 'All places are taken. The waitlist is open.', action: 'Join waitlist' }
  }
  return { kind: 'open', label: 'Places available', note: 'Registration is free.', action: 'Register' }
}

// Description text as paragraphs: blank lines separate them.
export function paragraphs(text) {
  return typeof text === 'string' ? text.split(/\n\s*\n/).map(block => block.trim()).filter(Boolean) : []
}
