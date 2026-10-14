import { useEffect, useId, useRef, useState } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { TextLink } from '../../components/actions/Actions'
import { signIn } from '../../api/auth'
import { useCountdown } from '../../hooks/useCountdown'
import { useDocumentTitle } from '../../hooks/useDocumentTitle'
import { parseIntentEntry } from '../../intent/returnIntent'
import { signedInDestination } from '../../session/destinations'
import { SessionPending } from '../../session/RequireSession'
import { ANONYMOUS, AUTHENTICATED, RESOLVING } from '../../session/sessionModel'
import { useSession } from '../../session/useSession'
import { rememberPendingEmail } from '../../session/pendingRegistration'
import { describeSignInError, SIGN_IN_COPY } from '../../session/signInErrors'
import './Auth.css'

// /auth/sign-in. Signed in already → signedInDestination(). Anonymous or
// unavailable → the form (an outage must not hide it). While /auth/me is
// first in flight, a neutral state. A signed-in visitor arriving with intent
// parameters waits until AppLayout's entry hook has written the intent and
// removed them (its effect runs after this page renders), so the intent's
// destination is the one followed.
export default function SignIn() {
  useDocumentTitle('Sign in')
  const { status, refresh, signedOut } = useSession()
  const { search } = useLocation()
  if (status === AUTHENTICATED && parseIntentEntry(search).present) return <SessionPending />
  if (status === AUTHENTICATED) return <Navigate to={signedInDestination()} replace />
  if (status === RESOLVING) return <SessionPending />
  return <SignInForm refresh={refresh} signedOut={signedOut === true} />
}

// Sign in, then read /auth/me: the 204 alone is not the identity, and only
// /auth/me says the browser kept the cookie. The password is never held in
// React state, logged or stored; it is cleared after every refusal of it.
export function SignInForm({ refresh, signedOut = false, submit = signIn }) {
  const id = useId()
  const [email, setEmail] = useState('')
  const password = useRef(null)
  const summary = useRef(null)
  const [pending, setPending] = useState(false)
  const [failure, setFailure] = useState(null)
  const [attempt, setAttempt] = useState(0)
  const wait = useCountdown(failure?.retryAfter ?? null, attempt)

  useEffect(() => { if (failure) summary.current?.focus() }, [failure, attempt])

  const onSubmit = async event => {
    event.preventDefault()
    if (pending || wait > 0) return
    setPending(true)
    setFailure(null)
    let next
    try {
      await submit({ email, password: password.current.value })
      next = await refresh()
    } catch (error) {
      const described = describeSignInError(error)
      if (described.clearPassword) password.current.value = ''
      setFailure(described)
      setAttempt(value => value + 1)
      setPending(false)
      return
    }
    setPending(false)
    // Authenticated: SignIn redirects as the session view changes. null: a
    // newer read superseded this one and will settle the view.
    if (next?.status === ANONYMOUS) fail(SIGN_IN_COPY.notKept)
    else if (next && next.status !== AUTHENTICATED) fail(SIGN_IN_COPY.unreachable)
  }

  const fail = message => {
    setFailure({ message, fields: {}, retryAfter: null })
    setAttempt(value => value + 1)
  }

  const fieldError = name => failure?.fields?.[name]
  const describedBy = name => (fieldError(name) ? `${id}-${name}-error` : undefined)

  return (
    <section className="ws-section ws-auth" aria-labelledby="page-title">
      <div className="ws-auth-head">
        <p className="ws-info">WOLVSTREET Access</p>
        <h1 id="page-title">Sign in</h1>
      </div>
      {signedOut && !failure && <p className="ws-auth-status" role="status">You have signed out.</p>}
      {failure && (
        <div className="ws-form-error" ref={summary} tabIndex={-1}>
          <p><span className="ws-visually-hidden">Error: </span>{failure.message}</p>
          {wait > 0 && <p className="ws-info">Try again in {wait} s</p>}
          {failure.verificationRequired && (
            <TextLink to="/auth/check-email" onClick={() => rememberPendingEmail(email)}>Request a new verification link</TextLink>
          )}
        </div>
      )}
      <form className="ws-form" onSubmit={onSubmit} aria-busy={pending}>
        <div className="ws-field">
          <label htmlFor={`${id}-email`}>Email</label>
          <input id={`${id}-email`} name="email" type="email" autoComplete="username" required spellCheck={false}
            value={email} onChange={event => setEmail(event.target.value)}
            aria-invalid={fieldError('email') ? true : undefined} aria-describedby={describedBy('email')} />
          {fieldError('email') && <p className="ws-field-error" id={`${id}-email-error`}>{fieldError('email')}</p>}
        </div>
        <div className="ws-field">
          <label htmlFor={`${id}-password`}>Password</label>
          <input id={`${id}-password`} name="password" type="password" autoComplete="current-password" required maxLength={1024} ref={password}
            aria-invalid={fieldError('password') ? true : undefined} aria-describedby={describedBy('password')} />
          {fieldError('password') && <p className="ws-field-error" id={`${id}-password-error`}>{fieldError('password')}</p>}
        </div>
        <button type="submit" className="ws-button" disabled={pending || wait > 0}>{pending ? 'Signing in' : 'Sign in'}</button>
        <TextLink to="/auth/forgot" arrow={false}>Forgot your password?</TextLink>
      </form>
      <div className="ws-auth-aside">
        <p>New to WOLVSTREET?</p>
        <TextLink to="/auth/register">Create WOLVSTREET ID</TextLink>
      </div>
    </section>
  )
}
