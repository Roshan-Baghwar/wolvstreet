// The address a registration (or a refused sign-in) was made with, so the
// check-email page can offer to resend without asking again. It lives in this
// module's memory only: not in the URL, router state (which survives a
// reload in history.state), browser storage or the D-18 intent. A reload or a
// direct visit forgets it, and the page asks for the address.
let pendingEmail = ''

export function rememberPendingEmail(email) {
  pendingEmail = typeof email === 'string' ? email.trim() : ''
}

export function pendingRegistrationEmail() {
  return pendingEmail
}

export function forgetPendingEmail() {
  pendingEmail = ''
}
