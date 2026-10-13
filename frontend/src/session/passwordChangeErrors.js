// What the password-change page shows for each answer (Issue #134, G-1).
// Like signInErrors.js it branches on the status and the stable code only,
// never on the backend's message, except that a `password_rejected` message
// is the policy's own explanation and is shown on the new-password field.
//
// Every refusal the server answers with a status is a statement that nothing
// changed. A lost answer (no response, or a 5xx a proxy may have produced
// after the change committed) is not: the outcome is unknown, and the copy
// says so instead of claiming either result (Council review, Issue #134). It
// is never retried automatically.
//
// Each returns { message, fields, retryAfter, clearCurrent, sessionEnded, unconfirmed }.

export const PASSWORD_CHANGE_COPY = Object.freeze({
  checkFields: 'Check the highlighted fields.',
  currentIncorrect: 'The current password is incorrect. Your password has not been changed.',
  throttled: 'Too many password change attempts. Your password has not been changed. Try again when the timer ends.',
  throttledNoWait: 'Too many password change attempts. Your password has not been changed. Wait a few minutes, then try again.',
  sessionEnded: 'Your session has ended. Your password has not been changed. Sign in, then try again.',
  unconfirmed: 'WOLVSTREET could not confirm whether your password was changed. If you are asked to sign in, try your new password first; if it does not work, sign in with your current password and change it again.',
  unavailable: 'Your password cannot be changed right now. It has not been changed. Try again later.',
})

const BASE = Object.freeze({ fields: {}, retryAfter: null, clearCurrent: false, sessionEnded: false, unconfirmed: false })

// Request-schema field names, as the page's fields are named.
const FIELDS = { current_password: 'currentPassword', new_password: 'newPassword' }

export function describePasswordChangeError(error) {
  if (error?.status === 0 || error?.status >= 500) return { ...BASE, message: PASSWORD_CHANGE_COPY.unconfirmed, unconfirmed: true }
  if (error?.status === 401) return { ...BASE, message: PASSWORD_CHANGE_COPY.sessionEnded, sessionEnded: true }
  if (error?.status === 403 && error.code === 'current_password_incorrect') {
    return { ...BASE, message: PASSWORD_CHANGE_COPY.currentIncorrect, fields: { currentPassword: 'The current password is incorrect.' }, clearCurrent: true }
  }
  if (error?.status === 429) {
    // An absent or unreadable Retry-After is no wait at all: the form is
    // never disabled for a time nobody stated.
    const retryAfter = Number.isInteger(error.retryAfter) && error.retryAfter > 0 ? error.retryAfter : null
    return { ...BASE, message: retryAfter ? PASSWORD_CHANGE_COPY.throttled : PASSWORD_CHANGE_COPY.throttledNoWait, retryAfter }
  }
  if (error?.status === 422 && error.code === 'password_rejected') {
    return { ...BASE, message: PASSWORD_CHANGE_COPY.checkFields, fields: { newPassword: error.message } }
  }
  if (error?.status === 422) {
    const fields = {}
    for (const [name, message] of Object.entries(error.fields ?? {})) if (name in FIELDS) fields[FIELDS[name]] = message
    if (Object.keys(fields).length) return { ...BASE, message: PASSWORD_CHANGE_COPY.checkFields, fields }
  }
  // `request_origin_rejected` and anything unexpected: refused before any
  // change, and never a statement about the person's password.
  return { ...BASE, message: PASSWORD_CHANGE_COPY.unavailable }
}
