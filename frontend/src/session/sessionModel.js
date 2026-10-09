// The browser's view of the Layer 1 session (Issue #98). The server is the
// only authority: this is what the last /auth/me answer said, never proof of
// identity or permission, and every API call is authorized again.
//
//   resolving       the first /auth/me is in flight
//   authenticated   /auth/me answered 200 with the identity
//   anonymous       /auth/me answered its expected 401 authentication_required
//   unavailable     anything else: unreachable, 5xx, an unexpected answer
//
// Only the expected answer, 401 `authentication_required`, means anonymous. A
// 401 with no code or another code comes from something other than the
// session check (a proxy, a misrouted request, a deployment fault), and like
// any other failure that is not an answer about the session it never sends
// anyone to sign-in, so it cannot become a redirect loop or misrepresent a
// signed-in user as signed out.
export const RESOLVING = 'resolving'
export const AUTHENTICATED = 'authenticated'
export const ANONYMOUS = 'anonymous'
export const UNAVAILABLE = 'unavailable'

export const initialSession = Object.freeze({ status: RESOLVING, user: null })

export function sessionFromUser(user) {
  return { status: AUTHENTICATED, user }
}

export function sessionFromError(error) {
  return error?.status === 401 && error.code === 'authentication_required'
    ? { status: ANONYMOUS, user: null }
    : { status: UNAVAILABLE, user: null }
}

// Sign-out. A 204 is the only proof it happened. Any other answer the server
// gave (a 4xx such as `request_origin_rejected`) is a definite refusal: the
// session is untouched. No answer, or a 5xx, is ambiguous: the server may have
// ended the session and the reply been lost, so neither state is asserted and
// /auth/me decides.
export const SIGNED_OUT = 'signed-out'
export const REFUSED = 'refused'
export const AMBIGUOUS = 'ambiguous'

export function signOutOutcome(error) {
  if (!error) return SIGNED_OUT
  return error.status >= 400 && error.status < 500 ? REFUSED : AMBIGUOUS
}

// Re-reading /auth/me when the tab regains focus lets a sign-in in another tab,
// or a recovered backend, show up without a reload. It runs only while the
// view is anonymous or unavailable, never while a read is in flight, and at
// most once per interval, so focus events cannot become a request loop.
export const REVALIDATE_INTERVAL_MS = 15_000

export function shouldRevalidate({ status, inFlight, lastAt, now }) {
  if (inFlight) return false
  if (status !== ANONYMOUS && status !== UNAVAILABLE) return false
  return lastAt == null || now - lastAt >= REVALIDATE_INTERVAL_MS
}
