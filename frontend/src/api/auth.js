import { apiRequest } from './client'

// Layer 1 authentication on the application host (D-40). The session is the
// HttpOnly __Host- cookie the backend sets and clears; nothing here reads,
// stores or forwards a credential, and nothing is kept in localStorage or
// sessionStorage (Layer 1 §11.1).

// The current identity, or ApiError 401 `authentication_required`, one answer
// for every reason a session is not usable (none, expired, revoked, suspended,
// deactivated), so the browser cannot and does not tell them apart.
export function fetchCurrentUser({ signal } = {}) {
  return apiRequest('/auth/me', { signal })
}

// 204 with the cookie set; the identity is then read from /auth/me.
export function signIn({ email, password }) {
  return apiRequest('/auth/login', { method: 'POST', json: { email, password } })
}

// 204 whether or not a session existed; the cookie is cleared.
export function signOut() {
  return apiRequest('/auth/logout', { method: 'POST' })
}
