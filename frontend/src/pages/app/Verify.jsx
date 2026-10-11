import { useEffect, useId, useReducer, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { verifyEmail } from '../../api/auth'
import { ButtonLink, TextLink } from '../../components/actions/Actions'
import { Field, FormMessage } from '../../components/forms/Form'
import { useCountdown } from '../../hooks/useCountdown'
import { useDocumentTitle } from '../../hooks/useDocumentTitle'
import { describeVerificationError } from '../../session/lifecycleErrors'
import { initialVerification, verificationReducer } from '../../session/verificationLink'
import './Auth.css'

// /auth/verify#token=… (Layer 1 §6.2, D-53; Issue #98 slice B). The token is
// read once from the fragment, held in this page's memory and removed from
// the address bar at once, so it is not left in history, a reload or a
// shared address; it is never stored, logged or sent anywhere but
// POST /auth/verify-email. Activation needs it **and** the password chosen at
// registration. Verifying creates no session (D-18): the person then signs
// in. The page is not gated by a session or an intent, and changes neither.
// This route is the token's only owner (session/verificationLink.js): the
// form receives it and reports success, which drops it. A link opened while
// the page is showing (a fragment-only navigation: a new location, but the
// same document) replaces the state before its fragment is removed, and the
// form starts afresh for it (`key`). Locations are compared as objects:
// location keys cannot tell these navigations apart, because a browser
// fragment navigation carries no history state and so the same "default" key
// as the first load.
export default function Verify() {
  useDocumentTitle('Verify your email address')
  const location = useLocation()
  const { hash, pathname, search } = location
  const navigate = useNavigate()
  const [state, dispatch] = useReducer(verificationReducer, hash, initialVerification)
  const handled = useRef(location) // the location the state was last built from

  useEffect(() => {
    if (location !== handled.current) {
      handled.current = location
      if (hash) dispatch({ type: 'opened', hash })
    }
    if (hash) navigate({ pathname, search, hash: '' }, { replace: true })
  }, [location, hash, pathname, search, navigate])

  return <VerifyForm key={state.link} token={state.token} verified={state.verified} onVerified={() => dispatch({ type: 'verified' })} />
}

// Holds no copy of the token: it uses the one it is given, and on success
// tells the owner, which drops it.
export function VerifyForm({ token, verified = false, onVerified, submit = verifyEmail }) {
  const id = useId()
  const password = useRef(null)
  const message = useRef(null)
  const heading = useRef(null)
  const [pending, setPending] = useState(false)
  const [failure, setFailure] = useState(null)
  const [attempt, setAttempt] = useState(0)
  const wait = useCountdown(failure?.retryAfter ?? null, attempt)

  useEffect(() => { if (failure) message.current?.focus() }, [failure, attempt])
  useEffect(() => { if (verified) heading.current?.focus() }, [verified])

  const onSubmit = async event => {
    event.preventDefault()
    if (!token || pending || wait > 0) return
    setPending(true)
    setFailure(null)
    try {
      await submit({ token, password: password.current.value })
    } catch (error) {
      const described = describeVerificationError(error)
      if (described.clearPassword && password.current) password.current.value = ''
      setFailure(described)
      setAttempt(value => value + 1)
      setPending(false)
      return
    }
    setPending(false)
    onVerified()
  }

  if (verified) {
    return (
      <section className="ws-section ws-auth" aria-labelledby="page-title">
        <div className="ws-auth-head">
          <p className="ws-info">WOLVSTREET identity</p>
          <h1 id="page-title" ref={heading} tabIndex={-1}>Email address verified</h1>
        </div>
        <p className="ws-auth-line" role="status">Your email address is verified. Sign in to continue.</p>
        <p className="ws-auth-line">Verifying does not sign you in or register you for an event. If you were registering for an event, sign in and confirm your registration on the event’s page.</p>
        <ButtonLink to="/auth/sign-in">Sign in</ButtonLink>
      </section>
    )
  }

  if (!token) {
    return (
      <section className="ws-section ws-auth" aria-labelledby="page-title">
        <div className="ws-auth-head">
          <p className="ws-info">WOLVSTREET identity</p>
          <h1 id="page-title">Verification link not available</h1>
        </div>
        <p className="ws-auth-line">This page has no verification link to use. Open the link again from its email. Once the page has read a link, it removes it from the address bar, so reloading the page cannot use it again.</p>
        <div className="ws-auth-aside">
          <TextLink to="/auth/check-email">Request a new verification link</TextLink>
          <TextLink to="/auth/sign-in">Sign in</TextLink>
        </div>
      </section>
    )
  }

  return (
    <section className="ws-section ws-auth" aria-labelledby="page-title">
      <div className="ws-auth-head">
        <p className="ws-info">WOLVSTREET identity</p>
        <h1 id="page-title">Verify your email address</h1>
      </div>
      <p className="ws-auth-line">Enter the password you chose when you registered. It confirms that this registration is yours.</p>
      <FormMessage failure={failure} wait={wait} messageRef={message} />
      <form className="ws-form" onSubmit={onSubmit} aria-busy={pending}>
        <Field id={`${id}-password`} label="Password" name="password" type="password" autoComplete="current-password" required maxLength={1024}
          inputRef={password} />
        <button type="submit" className="ws-button" disabled={pending || wait > 0}>{pending ? 'Verifying' : 'Verify email address'}</button>
      </form>
      <div className="ws-auth-aside">
        <p>Link expired or no longer working?</p>
        <TextLink to="/auth/check-email">Request a new verification link</TextLink>
      </div>
    </section>
  )
}
