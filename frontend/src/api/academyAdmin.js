import { apiRequest } from './client.js'

// The admin Academy API (backend app/api/routes/academy_admin.py), ADMIN only:
// every call is authorized again by the server (get_current_admin), whatever
// the page shows. Milestone B-1 uses the event list, create, read and edit;
// B-2a adds sessions; B-2b the event lifecycle; B-3 reads the registration
// roster. Attendance and resources are later slices. Writes are same-origin, so the browser's Origin and
// Sec-Fetch-Site headers are the CSRF defence (D-44): no token.
const BASE = '/academy/admin/events'

export const EVENT_STATUSES = ['draft', 'published', 'cancelled', 'completed']

// Every event, newest first, drafts included; `status` narrows to one.
export function listAdminEvents({ status, signal } = {}) {
  const query = EVENT_STATUSES.includes(status) ? `?status=${status}` : ''
  return apiRequest(`${BASE}${query}`, { signal })
}

export function getAdminEvent(eventId, { signal } = {}) {
  return apiRequest(`${BASE}/${encodeURIComponent(eventId)}`, { signal })
}

// Creates a DRAFT event (EventCreate). 201 with the event.
export function createAdminEvent(fields) {
  return apiRequest(BASE, { method: 'POST', json: fields })
}

// A partial edit (EventUpdate): only the fields sent change.
export function updateAdminEvent(eventId, changes) {
  return apiRequest(`${BASE}/${encodeURIComponent(eventId)}`, { method: 'PATCH', json: changes })
}

// --- Event lifecycle (Milestone B-2b) -------------------------------------------------------------

// DRAFT → PUBLISHED; the server requires a scheduled session (BR-11).
export function publishAdminEvent(eventId) {
  return apiRequest(`${BASE}/${encodeURIComponent(eventId)}/publish`, { method: 'POST' })
}

// PUBLISHED → CANCELLED with a public reason; its scheduled sessions are
// cancelled with it (BR-14). Registrations are not changed.
export function cancelAdminEvent(eventId, reason) {
  return apiRequest(`${BASE}/${encodeURIComponent(eventId)}/cancel`, { method: 'POST', json: { reason } })
}

// PUBLISHED → COMPLETED, once no session is scheduled (BR-15).
export function completeAdminEvent(eventId) {
  return apiRequest(`${BASE}/${encodeURIComponent(eventId)}/complete`, { method: 'POST' })
}

// --- Sessions (Milestone B-2a) -------------------------------------------------------------------

// The event's sessions in display order (start, then sequence), every status.
export function listEventSessions(eventId, { signal } = {}) {
  return apiRequest(`${BASE}/${encodeURIComponent(eventId)}/sessions`, { signal })
}

// A SCHEDULED session on a draft or published event (SessionCreate). 201.
export function createEventSession(eventId, fields) {
  return apiRequest(`${BASE}/${encodeURIComponent(eventId)}/sessions`, { method: 'POST', json: fields })
}

const SESSIONS = '/academy/admin/sessions'

export function getEventSession(sessionId, { signal } = {}) {
  return apiRequest(`${SESSIONS}/${encodeURIComponent(sessionId)}`, { signal })
}

// A partial edit (SessionUpdate); changing a time is a reschedule.
export function updateEventSession(sessionId, changes) {
  return apiRequest(`${SESSIONS}/${encodeURIComponent(sessionId)}`, { method: 'PATCH', json: changes })
}

// SCHEDULED → CANCELLED with a reason; never cancels the event.
export function cancelEventSession(sessionId, reason) {
  return apiRequest(`${SESSIONS}/${encodeURIComponent(sessionId)}/cancel`, { method: 'POST', json: { reason } })
}

// SCHEDULED → COMPLETED. The backend does not check the time (a known gap).
export function completeEventSession(sessionId) {
  return apiRequest(`${SESSIONS}/${encodeURIComponent(sessionId)}/complete`, { method: 'POST' })
}

// --- Registrations (Milestone B-3, read-only) ----------------------------------------------------

// Every registration of the event, every status, in registration order
// (registered_at, then id). Not paginated. Read-only: the admin register,
// cancel and promote endpoints are not used by the console.
export function listEventRegistrations(eventId, { signal } = {}) {
  return apiRequest(`${BASE}/${encodeURIComponent(eventId)}/registrations`, { signal })
}
