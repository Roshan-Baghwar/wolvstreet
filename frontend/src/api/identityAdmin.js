import { apiRequest } from './client.js'

// The admin identity API (backend app/api/routes/identity_admin.py, G-3A),
// ADMIN only: every call is authorized again by the server
// (get_current_admin), whatever the page shows, and the server alone decides
// whether a lifecycle action applies. Writes are same-origin, so the
// browser's Origin and Sec-Fetch-Site headers are the CSRF defence (D-44): no
// token. An address only ever travels in a POST body, never in a URL.
const BASE = '/admin/identities'

// The identity with exactly this address (the server trims and lower-cases
// it). There is no listing, prefix or partial search. 404
// identity_not_found when there is none.
export function lookupIdentity(email, { signal } = {}) {
  return apiRequest(`${BASE}/lookup`, { method: 'POST', json: { email }, signal })
}

export function getIdentity(identityId, { signal } = {}) {
  return apiRequest(`${BASE}/${encodeURIComponent(identityId)}`, { signal })
}

// ACTIVE → SUSPENDED: every session of the identity is revoked and every
// outstanding password-reset link invalidated. 409 when stale, self or ADMIN.
export function suspendIdentity(identityId) {
  return apiRequest(`${BASE}/${encodeURIComponent(identityId)}/suspend`, { method: 'POST' })
}

// SUSPENDED → ACTIVE: revoked sessions stay revoked; the person signs in again.
export function restoreIdentity(identityId) {
  return apiRequest(`${BASE}/${encodeURIComponent(identityId)}/restore`, { method: 'POST' })
}
