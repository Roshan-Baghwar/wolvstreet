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

// The published Terms of Service and Privacy Policy versions (D-20), or
// ApiError 503 `registration_unavailable` while either is unpublished.
export function fetchRegistrationTerms({ signal } = {}) {
  return apiRequest('/auth/registration-terms', { signal })
}

// 202 for every address and every outcome (new, restarted pending, or any
// other identity left unchanged): it never says which, nor that an email was
// sent (D-17, D-53).
export function register({ email, password, fullName, termsOfServiceVersion, privacyPolicyVersion }) {
  return apiRequest('/auth/register', {
    method: 'POST',
    json: {
      email, password, full_name: fullName,
      accepted_terms_of_service_version: termsOfServiceVersion,
      accepted_privacy_policy_version: privacyPolicyVersion,
    },
  })
}

// 202 for every address and outcome; never says whether anything was queued.
export function resendVerification({ email }) {
  return apiRequest('/auth/resend-verification', { method: 'POST', json: { email } })
}

// Both proofs (D-53): the link's token and the current candidate password.
// Creates no session (D-18).
export function verifyEmail({ token, password }) {
  return apiRequest('/auth/verify-email', { method: 'POST', json: { token, password } })
}

// Authenticated password change (D-29). 204 with a new session cookie set for
// this browser; every other session of the identity is revoked. Both
// passwords go in the body only.
export function changePassword({ currentPassword, newPassword }) {
  return apiRequest('/auth/change-password', {
    method: 'POST',
    json: { current_password: currentPassword, new_password: newPassword },
  })
}

// 202 for every address and every outcome; never says whether the address
// has an identity, nor whether a reset link was or will be issued (D-10).
export function requestPasswordReset({ email }) {
  return apiRequest('/auth/password-reset/request', { method: 'POST', json: { email } })
}

// The reset link's token and the new password, in the body only (D-10). 204
// with every session of the identity revoked and this browser's cookie
// cleared; creates no session.
export function completePasswordReset({ token, newPassword }) {
  return apiRequest('/auth/password-reset/complete', { method: 'POST', json: { token, new_password: newPassword } })
}
