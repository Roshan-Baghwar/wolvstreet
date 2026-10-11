import { apiRequest } from './client.js'

// The public Academy API (backend app/api/routes/academy_public.py). No
// authentication; published events are returned soonest first.
export function listPublicEvents({ status = 'published', signal } = {}) {
  return apiRequest(`/academy/events?status=${encodeURIComponent(status)}`, { signal })
}

// One public event with its description and sessions. Draft and unknown
// events are a 404 (academy_event_not_found); the response carries no join
// details, attendee data or counts.
export function getPublicEvent(slug, { signal } = {}) {
  return apiRequest(`/academy/events/${encodeURIComponent(slug)}`, { signal })
}

// The published Academy participation-policy version (OQ-4, Academy spec
// §9.9.4): 200 {policy, version}, or 503 academy_registration_unavailable
// while none is published. Identity-free and no-store; the version is an
// opaque identifier, sent back exactly as received.
export function getParticipationPolicy({ signal } = {}) {
  return apiRequest('/academy/participation-policy', { signal, cache: 'no-store' })
}

// The caller's registrations (participant API, session cookie), grouped
// {upcoming, past, cancelled}; each carries event_id, status and the latest
// acknowledgement.
export function listMyRegistrations({ signal } = {}) {
  return apiRequest('/academy/me/registrations', { signal })
}

// Register for an event, acknowledging exactly the policy version that was
// shown (Academy spec §9.9.4). 201 created; 200 returned or re-activated.
export function registerForEvent({ eventId, participationPolicyVersion }) {
  return apiRequest('/academy/me/registrations', {
    method: 'POST',
    json: { event_id: eventId, participation_policy_version: participationPolicyVersion },
  })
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
