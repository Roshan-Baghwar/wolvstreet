import { useEffect, useId, useRef, useState } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { register } from '../../api/auth'
import { TextLink } from '../../components/actions/Actions'
import { Consent, Field, FormMessage } from '../../components/forms/Form'
import { useCountdown } from '../../hooks/useCountdown'
import { useDocumentTitle } from '../../hooks/useDocumentTitle'
import { usePublicEvent } from '../../hooks/usePublicEvent'
import { useRegistrationTerms } from '../../hooks/useRegistrationTerms'
import { parseIntentEntry, returnIntent } from '../../intent/returnIntent'
import { signedInDestination } from '../../session/destinations'
import { describeRegistrationError } from '../../session/lifecycleErrors'
import { rememberPendingEmail } from '../../session/pendingRegistration'
import { SessionPending } from '../../session/RequireSession'
import { AUTHENTICATED, RESOLVING } from '../../session/sessionModel'
import { useSession } from '../../session/useSession'
import './Auth.css'

// /auth/register (Issue #98 slice B). Standalone registration is an open
// product question (FQ-20), so the form is shown only inside an intent: a
// valid, unexpired academy.event.register return intent (D-18). That is a
// presentation gate, not authorization: the API is public by design and
// decides everything. Without an intent the page explains where accounts
// come from and shows no form. Nothing in the public product emits such an
// intent yet, so registration is deliberately unreachable from it.
export default function Register() {
  useDocumentTitle('Register')
  const { status } = useSession()
  const { key, search } = useLocation()
  const [intent, setIntent] = useState(undefined) // undefined until read

  // An intent-bearing entry is written by AppLayout's entry hook, whose
  // effect runs after this one; it then removes the parameters, which is a
  // new location, and the intent is read then.
  useEffect(() => {
    if (!parseIntentEntry(search).present) setIntent(returnIntent.read())
  }, [key, search])

  if (status === AUTHENTICATED) return <Navigate to={signedInDestination()} replace />
  if (status === RESOLVING || intent === undefined) return <SessionPending />
  if (intent?.kind !== 'academy.event.register') return <RegistrationFallback />
  return <RegistrationPage intent={intent} onCancel={() => { returnIntent.cancel(); setIntent(null) }} />
}

export function RegistrationFallback() {
  return (
    <section className="ws-section ws-auth" aria-labelledby="page-title">
      <div className="ws-auth-head">
        <p className="ws-info">WOLVSTREET identity</p>
        <h1 id="page-title">Registration</h1>
      </div>
      <p className="ws-auth-line">Accounts are created when you register for an Academy event. Event registration is not open yet, so an account cannot be created here.</p>
      <div className="ws-auth-aside">
        <TextLink to="/academy">Browse the Academy</TextLink>
        <TextLink to="/auth/sign-in">Sign in</TextLink>
      </div>
    </section>
  )
}

function RegistrationPage({ intent, onCancel }) {
  const terms = useRegistrationTerms()
  const navigate = useNavigate()
  const onRegistered = email => {
    rememberPendingEmail(email)
    navigate('/auth/check-email', { state: { registered: true } })
  }
  return <RegistrationForm intent={intent} terms={terms} onCancel={onCancel} onRegistered={onRegistered} />
}

// The intent's context strip (UX §13.1): what the account is being created
// for, with a visible way to stop.
function IntentContext({ slug, onCancel }) {
  const event = usePublicEvent(slug)
  return (
    <aside className="ws-intent" aria-label="What you are doing">
      <p className="ws-info">Academy event registration</p>
      <p className="ws-intent-title">{event.status === 'ready' ? event.event.title : slug}</p>
      <button type="button" className="ws-text-link" onClick={onCancel}><span>Cancel</span></button>
    </aside>
  )
}

// The form itself; `terms` is useRegistrationTerms()'s state. It can be
// submitted only with discovered versions, sent back exactly as received.
// The password is never React state; it is cleared after every refusal.
export function RegistrationForm({ intent, terms, onCancel, onRegistered, submit = register }) {
  const id = useId()
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [accepted, setAccepted] = useState({ termsOfService: false, privacyPolicy: false })
  const password = useRef(null)
  const message = useRef(null)
  const [pending, setPending] = useState(false)
  const [failure, setFailure] = useState(null)
  const [attempt, setAttempt] = useState(0)
  const wait = useCountdown(failure?.retryAfter ?? null, attempt)
  const ready = terms.status === 'ready'

  useEffect(() => { if (failure) message.current?.focus() }, [failure, attempt])

  const onSubmit = async event => {
    event.preventDefault()
    if (!ready || pending || wait > 0) return
    setPending(true)
    setFailure(null)
    try {
      await submit({
        email: email.trim(), password: password.current.value, fullName: fullName.trim(),
        termsOfServiceVersion: terms.terms.termsOfService, privacyPolicyVersion: terms.terms.privacyPolicy,
      })
    } catch (error) {
      const described = describeRegistrationError(error)
      if (described.clearPassword && password.current) password.current.value = ''
      if (described.refreshTerms) {
        setAccepted({ termsOfService: false, privacyPolicy: false })
        terms.reload()
      }
      setFailure(described)
      setAttempt(value => value + 1)
      setPending(false)
      return
    }
    password.current.value = ''
    setPending(false)
    onRegistered(email.trim())
  }

  const fieldError = name => failure?.fields?.[name]

  return (
    <section className="ws-section ws-auth" aria-labelledby="page-title">
      <div className="ws-auth-head">
        <p className="ws-info">WOLVSTREET identity</p>
        <h1 id="page-title">Create your account</h1>
      </div>
      <IntentContext slug={intent.params.slug} onCancel={onCancel} />
      <p className="ws-auth-line">One WOLVSTREET identity is used across every environment. After registering, you verify your email address, then sign in.</p>
      <FormMessage failure={failure} wait={wait} messageRef={message} />
      {terms.status === 'loading' && <p className="ws-info" aria-live="polite">Loading the current Terms of Service and Privacy Policy.</p>}
      {terms.status === 'unavailable' && <p className="ws-auth-status" role="status">Registration is not available yet: the Terms of Service and Privacy Policy are not published.</p>}
      {terms.status === 'error' && (
        <div className="ws-auth-status" role="status">
          <p>The current Terms of Service and Privacy Policy could not be loaded, so registration cannot continue.</p>
          <button type="button" className="ws-text-link" onClick={terms.reload}><span>Try again</span></button>
        </div>
      )}
      <form className="ws-form" onSubmit={onSubmit} aria-busy={pending}>
        <Field id={`${id}-name`} label="Full name" name="full_name" type="text" autoComplete="name" required maxLength={200}
          value={fullName} onChange={event => setFullName(event.target.value)} error={fieldError('fullName')} disabled={!ready} />
        <Field id={`${id}-email`} label="Email" name="email" type="email" autoComplete="email" required spellCheck={false}
          value={email} onChange={event => setEmail(event.target.value)} error={fieldError('email')} disabled={!ready} />
        <Field id={`${id}-password`} label="Password" name="password" type="password" autoComplete="new-password" required maxLength={256}
          hint="12 to 128 characters. You will need it to verify your email address." inputRef={password} error={fieldError('password')} disabled={!ready} />
        {ready && (
          <fieldset className="ws-consents">
            <legend>Consent</legend>
            <Consent id={`${id}-terms`} name="accept_terms" required checked={accepted.termsOfService}
              onChange={event => setAccepted(value => ({ ...value, termsOfService: event.target.checked }))}>
              I accept the WOLVSTREET Terms of Service, version <span className="ws-version">{terms.terms.termsOfService}</span>.
            </Consent>
            <Consent id={`${id}-privacy`} name="accept_privacy" required checked={accepted.privacyPolicy}
              onChange={event => setAccepted(value => ({ ...value, privacyPolicy: event.target.checked }))}>
              I accept the WOLVSTREET Privacy Policy, version <span className="ws-version">{terms.terms.privacyPolicy}</span>.
            </Consent>
          </fieldset>
        )}
        <button type="submit" className="ws-button" disabled={!ready || pending || wait > 0}>{pending ? 'Registering' : 'Register'}</button>
      </form>
      <div className="ws-auth-aside">
        <p>Already have a WOLVSTREET identity?</p>
        <TextLink to="/auth/sign-in">Sign in</TextLink>
      </div>
    </section>
  )
}
