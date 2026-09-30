import { apiRequest } from './client.js'

// The public Academy API (backend app/api/routes/academy_public.py). No
// authentication; published events are returned soonest first.
export function listPublicEvents({ status = 'published', signal } = {}) {
  return apiRequest(`/academy/events?status=${encodeURIComponent(status)}`, { signal })
}

// The backend serialises instants as naive UTC ("2026-10-10T13:00:00"), so an
// instant without an offset is read as UTC, never as the visitor's local time.
export function parseInstant(value) {
  if (typeof value !== 'string' || !value) return null
  const date = new Date(/(Z|[+-]\d\d:?\d\d)$/i.test(value) ? value : `${value}Z`)
  return Number.isNaN(date.getTime()) ? null : date
}

// Published events that have a schedule and have not yet ended, soonest first.
export function upcomingEvents(events, { now = new Date(), limit = 3 } = {}) {
  if (!Array.isArray(events)) throw new TypeError('Expected a list of events')
  return events
    .map(event => ({ event, start: parseInstant(event?.starts_at), end: parseInstant(event?.ends_at) }))
    .filter(({ event, start, end }) => event?.status === 'published' && start && (end || start) > now)
    .sort((a, b) => a.start - b.start)
    .slice(0, limit)
    .map(({ event }) => event)
}
