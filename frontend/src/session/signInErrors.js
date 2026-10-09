// What the sign-in form shows for each answer (Issue #98). It branches on the
// status and the stable code only; the backend's message is never matched.
// `invalid_credentials` is one answer for an unknown address, a wrong
// password, and a suspended or deactivated identity, and stays one message.
export const SIGN_IN_COPY = Object.freeze({
  invalid: 'Incorrect email or password.',
  // Says what is required and what to do, never that an email was sent or
  // delivered: there is no production email delivery yet (Issue #98).
  verification: 'This email address must be verified before you can sign in. If you have a verification link, open it to verify your address, then sign in.',
  throttled: 'Too many sign-in attempts. Try again when the timer ends.',
  unavailable: 'Sign-in is not available right now. Try again later.',
  unreachable: 'WOLVSTREET could not be reached. Check your connection and try again.',
  notKept: 'You signed in, but this browser did not keep the session. Check that cookies are allowed for this site, then try again.',
})

// { message, fields, retryAfter, clearPassword }, plus verificationRequired
// when the page should offer the way to verify.
export function describeSignInError(error) {
  const base = { fields: {}, retryAfter: null, clearPassword: false }
  if (error?.status === 401 && error.code === 'invalid_credentials') return { ...base, message: SIGN_IN_COPY.invalid, clearPassword: true }
  if (error?.status === 403 && error.code === 'email_verification_required') return { ...base, message: SIGN_IN_COPY.verification, clearPassword: true, verificationRequired: true }
  if (error?.status === 429) return { ...base, message: SIGN_IN_COPY.throttled, retryAfter: error.retryAfter ?? null }
  if (error?.status === 422 && Object.keys(error.fields ?? {}).length) {
    return { ...base, message: 'Check the highlighted fields.', fields: { ...error.fields } }
  }
  if (error?.status === 0 || error?.status >= 500) return { ...base, message: SIGN_IN_COPY.unreachable }
  // `request_origin_rejected` and anything unexpected: a deployment or
  // request-boundary fault, never a statement about the person's account.
  return { ...base, message: SIGN_IN_COPY.unavailable }
}
