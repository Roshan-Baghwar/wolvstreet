// What the registration, resend and verification pages show for each answer
// (Issue #98 slice B). Like signInErrors.js, they branch on status and the
// stable code only, never on the backend's message, and keep the backend's
// generic answers generic: nothing here can tell whether an address has an
// identity, what state it is in, or whether an email was sent.
//
// Each returns { message, fields, retryAfter, clearPassword, refreshTerms }.

export const LIFECYCLE_COPY = Object.freeze({
  checkFields: 'Check the highlighted fields.',
  unreachable: 'WOLVSTREET could not be reached. Check your connection and try again.',
  unavailable: 'This is not available right now. Try again later.',
  registrationThrottled: 'Too many registration attempts from this connection. Try again when the timer ends.',
  consentChanged: 'The Terms of Service or Privacy Policy has changed. Review the current versions and accept them again.',
  resendThrottled: 'Too many requests from this connection. Try again when the timer ends.',
  verificationFailed: 'This verification link is invalid or has expired, or the password is not the one you chose when you registered.',
  verificationThrottled: 'Too many verification attempts from this connection. Try again when the timer ends.',
})

const BASE = Object.freeze({ fields: {}, retryAfter: null, clearPassword: false, refreshTerms: false })

// Request-schema field names, as the page's fields are named.
const REGISTRATION_FIELDS = { email: 'email', password: 'password', full_name: 'fullName' }

function transport(error) {
  if (error?.status === 0 || error?.status >= 500) return { ...BASE, message: LIFECYCLE_COPY.unreachable }
  return null
}

export function describeRegistrationError(error) {
  // Nothing is published, so no registration can succeed: blocked, not an outage.
  if (error?.code === 'registration_unavailable') return { ...BASE, message: LIFECYCLE_COPY.unavailable, clearPassword: true }
  const failed = transport(error)
  if (failed) return { ...failed, clearPassword: true }
  if (error?.status === 429) return { ...BASE, message: LIFECYCLE_COPY.registrationThrottled, retryAfter: error.retryAfter ?? null, clearPassword: true }
  if (error?.status === 422) {
    switch (error.code) {
      case 'invalid_email': return { ...BASE, message: LIFECYCLE_COPY.checkFields, fields: { email: error.message }, clearPassword: true }
      case 'invalid_full_name': return { ...BASE, message: LIFECYCLE_COPY.checkFields, fields: { fullName: error.message }, clearPassword: true }
      // The policy's own explanation (length, a common or breached password,
      // one built from the name or address): display text about the
      // password, never the password.
      case 'password_rejected': return { ...BASE, message: LIFECYCLE_COPY.checkFields, fields: { password: error.message }, clearPassword: true }
      case 'consent_version_mismatch': return { ...BASE, message: LIFECYCLE_COPY.consentChanged, clearPassword: true, refreshTerms: true }
      case '': {
        const fields = {}
        let consent = false
        for (const [name, message] of Object.entries(error.fields ?? {})) {
          if (name in REGISTRATION_FIELDS) fields[REGISTRATION_FIELDS[name]] = message
          else if (name.startsWith('accepted_')) consent = true
        }
        if (consent) return { ...BASE, message: LIFECYCLE_COPY.consentChanged, fields, clearPassword: true, refreshTerms: true }
        if (Object.keys(fields).length) return { ...BASE, message: LIFECYCLE_COPY.checkFields, fields, clearPassword: true }
        break
      }
      default: break
    }
  }
  // `registration_unavailable`, `request_origin_rejected`, anything else.
  return { ...BASE, message: LIFECYCLE_COPY.unavailable, clearPassword: true }
}

export function describeResendError(error) {
  const failed = transport(error)
  if (failed) return failed
  if (error?.status === 429) return { ...BASE, message: LIFECYCLE_COPY.resendThrottled, retryAfter: error.retryAfter ?? null }
  if (error?.status === 422 && error.fields?.email) return { ...BASE, message: LIFECYCLE_COPY.checkFields, fields: { email: error.fields.email } }
  return { ...BASE, message: LIFECYCLE_COPY.unavailable }
}

// Every refusal of the two proofs is one answer (`verification_failed`): an
// unknown, expired, consumed or superseded token, a wrong password, an
// identity no longer pending. A malformed request is reported the same way.
export function describeVerificationError(error) {
  const failed = transport(error)
  if (failed) return { ...failed, clearPassword: true }
  if (error?.status === 429) return { ...BASE, message: LIFECYCLE_COPY.verificationThrottled, retryAfter: error.retryAfter ?? null, clearPassword: true }
  if ((error?.status === 400 && error.code === 'verification_failed') || error?.status === 422) {
    return { ...BASE, message: LIFECYCLE_COPY.verificationFailed, clearPassword: true }
  }
  return { ...BASE, message: LIFECYCLE_COPY.unavailable, clearPassword: true }
}

// The token from a verification link's fragment (`#token=…`, Layer 1 §6.2),
// or null when there is none or it cannot be one (the backend bounds it to
// 128 characters). Only the fragment is read: never the query string.
export function verificationToken(hash) {
  if (typeof hash !== 'string' || !hash.startsWith('#')) return null
  let token
  try {
    token = new URLSearchParams(hash.slice(1)).getAll('token')
  } catch {
    return null
  }
  if (token.length !== 1) return null
  return /^[A-Za-z0-9_-]{1,128}$/.test(token[0]) ? token[0] : null
}
