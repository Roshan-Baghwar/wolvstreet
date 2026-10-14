// What the password-reset pages show for each answer (Issue #138, G-2B).
// Like the other maps they branch on the status and the stable code only,
// never on the backend's message, except that a `password_rejected` message
// is the policy's own explanation and is shown on the new-password field.
//
// The request page keeps the backend's one answer one answer: nothing here
// can tell whether an address has an identity, whether it can be reset, or
// whether a link was issued or delivered. On the reset page every refusal the
// server answers with a status is a statement that nothing changed; a lost
// answer (no response, or a 5xx a proxy may have produced after the reset
// committed) is not, and the copy says the outcome is unknown. Neither is
// ever retried automatically.

export const PASSWORD_RESET_COPY = Object.freeze({
  checkFields: 'Check the highlighted fields.',
  // /auth/forgot
  requestLead: 'Enter the email address of your WOLVSTREET ID to request a password reset link. The link lets you choose a new password; it does not sign you in.',
  // Issue #138 Council review: a newer request does not by itself replace an
  // earlier link, so the copy never says to use "the most recent" one.
  accepted: 'Request received. The answer is the same for every address, so this page cannot confirm whether a reset link was issued or delivered. A reset link can be used once and expires after a while, and it can stop working if a newer reset link is issued.',
  requestUnreachable: 'WOLVSTREET could not be reached. Check your connection and try again.',
  requestThrottled: 'Too many requests from this connection. Try again when the timer ends.',
  requestThrottledNoWait: 'Too many requests from this connection. Wait a few minutes, then try again.',
  requestUnavailable: 'Password reset is not available right now. Try again later.',
  // /auth/reset
  resetLead: 'Choose a new password for your WOLVSTREET ID. Setting it signs you out on every browser and device, including this one; you then sign in with the new password.',
  // One answer for a link the page cannot use and a link the server refused
  // (Issue #138 Council decision 1): neither says which.
  unusable: 'This password reset link cannot be used. It may be incomplete, expired or already used, or a newer reset link may have replaced it. If you have just set a new password, sign in with it; otherwise, request a new link.',
  reloaded: 'Once this page has read a link, it removes it from the address bar, so reloading the page cannot use it again.',
  reset: 'Your password has been reset. Every browser and device where you were signed in has been signed out, including this one. Sign in with your new password.',
  throttled: 'Too many password reset attempts from this connection. Your password has not been changed. Try again when the timer ends.',
  throttledNoWait: 'Too many password reset attempts from this connection. Your password has not been changed. Wait a few minutes, then try again.',
  unconfirmed: 'WOLVSTREET could not confirm whether your new password was set. You can try again with this link. If the link no longer works, your new password may already be set: try signing in with it.',
  unavailable: 'Your password cannot be reset right now. It has not been changed. Try again later.',
})

const COPY = PASSWORD_RESET_COPY

// An absent or unreadable Retry-After is no wait at all: the form is never
// disabled for a time nobody stated.
const statedWait = error => (Number.isInteger(error?.retryAfter) && error.retryAfter > 0 ? error.retryAfter : null)

const REQUEST_BASE = Object.freeze({ fields: {}, retryAfter: null })

// Each returns { message, fields, retryAfter }.
export function describeResetRequestError(error) {
  if (error?.status === 0 || error?.status >= 500) return { ...REQUEST_BASE, message: COPY.requestUnreachable }
  if (error?.status === 429) {
    const retryAfter = statedWait(error)
    return { ...REQUEST_BASE, message: retryAfter ? COPY.requestThrottled : COPY.requestThrottledNoWait, retryAfter }
  }
  if (error?.status === 422 && error.fields?.email) return { ...REQUEST_BASE, message: COPY.checkFields, fields: { email: error.fields.email } }
  // `request_origin_rejected` and anything unexpected.
  return { ...REQUEST_BASE, message: COPY.requestUnavailable }
}

const RESET_BASE = Object.freeze({ fields: {}, retryAfter: null, unusable: false, unconfirmed: false })

// Each returns { message, fields, retryAfter, unusable, unconfirmed }.
// `unusable` (the one `password_reset_failed` answer) drops the token; every
// other answer keeps it, so a usable link survives a policy refusal, a wait
// or a lost answer.
export function describeResetCompletionError(error) {
  if (error?.status === 0 || error?.status >= 500) return { ...RESET_BASE, message: COPY.unconfirmed, unconfirmed: true }
  if (error?.status === 400 && error.code === 'password_reset_failed') return { ...RESET_BASE, message: COPY.unusable, unusable: true }
  if (error?.status === 429) {
    const retryAfter = statedWait(error)
    return { ...RESET_BASE, message: retryAfter ? COPY.throttled : COPY.throttledNoWait, retryAfter }
  }
  if (error?.status === 422 && error.code === 'password_rejected') {
    return { ...RESET_BASE, message: COPY.checkFields, fields: { newPassword: error.message } }
  }
  if (error?.status === 422 && error.fields?.new_password) {
    return { ...RESET_BASE, message: COPY.checkFields, fields: { newPassword: error.fields.new_password } }
  }
  // `request_origin_rejected`, the host check's 400 and anything unexpected:
  // refused before any change, and never a statement about the link.
  return { ...RESET_BASE, message: COPY.unavailable }
}
