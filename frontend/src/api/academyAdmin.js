import { apiRequest } from './client.js'

// The admin Academy API (backend app/api/routes/academy_admin.py), ADMIN only:
// every call is authorized again by the server (get_current_admin), whatever
// the page shows. Milestone B-1 uses only the event list, create, read and
// edit; lifecycle actions, sessions, the roster, attendance and resources
// are later slices. Writes are same-origin, so the browser's Origin and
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
