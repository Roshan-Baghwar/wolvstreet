import { useEffect, useId, useRef, useState } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { register } from '../../api/auth'
import { TextLink } from '../../components/actions/Actions'
import { EventContext } from '../../components/academy/EventContext'
import { registrationState } from '../../components/academy/eventDetail'
import { canConfirm } from '../../components/academy/registration'
import { Consent, Field, FormMessage } from '../../components/forms/Form'
import { useCountdown } from '../../hooks/useCountdown'
import { useDocumentTitle } from '../../hooks/useDocumentTitle'
import { usePublicEvent } from '../../hooks/usePublicEvent'
import { useRegistrationTerms } from '../../hooks/useRegistrationTerms'
import { parseIntentEntry, returnIntent } from '../../intent/returnIntent'
import { useDropEventIntent } from '../../intent/useDropEventIntent'
import { signedInDestination } from '../../session/destinations'
import { describeRegistrationError } from '../../session/lifecycleErrors'
import { rememberPendingEmail } from '../../session/pendingRegistration'
import { SessionPending } from '../../session/RequireSession'
import { AUTHENTICATED, RESOLVING } from '../../session/sessionModel'
import { useSession } from '../../session/useSession'
import { EventState, EventUnavailable, LoadFailed, Loading } from './EventRegistration'
import './Auth.css'

// /auth/register (Issue #98 slice B): create a WOLVSTREET ID. Anyone may
// create one, with or without an intent (FQ-20 reversed, Issue #106); the API
// is public by design and decides everything. With a valid, unexpired
// academy.event.register return intent (D-18) the event is kept in context,
// and its event must be registrable now, by the same rule as the bridge (F-1);
// otherwise its state is shown, with no form, and the intent is dropped.
// Creating an ID never registers anyone for an event or grants any
// participation.
export default function Register() {
  useDocumentTitle('Create WOLVSTREET ID')
  const { status } = useSession()
  const { key, search } = useLocation()
  const [intent, setIntent] = useState(undefined) // undefined until read

  // An intent-bearing entry is written by AppLayout's entry hook, whose
  // effect runs after this one; it then removes the parameters, which is a
  // new location, and the intent is read then.
  useEffect(() => {
    if (!parseIntentEntry(search).present) setIntent(returnIntent.read())
  }, [key, search])

  // As on sign-in: with intent parameters still in the address, the entry
  // hook has not written the intent yet, so wait for it.
  if (status === AUTHENTICATED && parseIntentEntry(search).present) return <SessionPending />
  if (status === AUTHENTICATED) return <Navigate to={signedInDestination()} replace />
  if (status === RESOLVING || intent === undefined) return <SessionPending />
  if (intent?.kind !== 'academy.event.register') return <RegistrationTerms intent={null} event={null} />
  return <RegistrationPage intent={intent} onCancel={() => { returnIntent.cancel(); setIntent(null) }} />
}

function RegistrationPage({ intent, onCancel }) {
  const slug = intent.params.slug
  return (
    <RegistrationGate slug={slug} loaded={usePublicEvent(slug)}>
      {event => <RegistrationTerms intent={intent} event={event} onCancel={onCancel} />}
    </RegistrationGate>
  )
}

// The form only for an event that can be registered for now (F-1); `loaded`
// is usePublicEvent()'s state, and `children` renders the form for the event.
export function RegistrationGate({ slug, loaded, children }) {
  const { status, event, retry } = loaded
  const eligible = status === 'ready' && canConfirm(event)
  useDropEventIntent(slug, status === 'not-found' || (status === 'ready' && !eligible))
  if (status === 'loading') return <Loading />
  if (status === 'not-found') return <EventUnavailable />
  if (status === 'error') return <LoadFailed onRetry={retry} line="The event could not be loaded, so account creation for it cannot continue. Nothing has been changed." />
  if (!eligible) return <EventState event={event} state={registrationState(event)} />
  return children(event)
}

function RegistrationTerms({ intent, event, onCancel }) {
  const terms = useRegistrationTerms()
  const navigate = useNavigate()
  const onRegistered = email => {
    rememberPendingEmail(email)
    navigate('/auth/check-email', { state: { registered: true } })
  }
  return <RegistrationForm intent={intent} event={event} terms={terms} onCancel={onCancel} onRegistered={onRegistered} />
}


// The form itself; `terms` is useRegistrationTerms()'s state. With an event
// `intent`, `event` is its live event (its slug stands in without it); with
// none (`intent` null) it creates a WOLVSTREET ID on its own. It can be
// submitted only with discovered versions, sent back exactly as received.
// The password is never React state; it is cleared after every refusal.
const CREATE_COPY = Object.freeze({
  standalone: 'Your WOLVSTREET ID establishes who you are across WOLVSTREET. It does not register you for anything. After creating it, you verify your email address, then sign in.',
  forEvent: 'One WOLVSTREET ID works across WOLVSTREET. After creating it, you verify your email address, then sign in and confirm your event registration.',
})

export function RegistrationForm({ intent, event = null, terms, onCancel, onRegistered, submit = register }) {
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
        <p className="ws-info">WOLVSTREET Access</p>
        <h1 id="page-title">Create your WOLVSTREET ID</h1>
      </div>
      {intent && <EventContext event={event} slug={intent.params.slug} onCancel={onCancel} />}
      <p className="ws-auth-line">{intent ? CREATE_COPY.forEvent : CREATE_COPY.standalone}</p>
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
        <button type="submit" className="ws-button" disabled={!ready || pending || wait > 0}>{pending ? 'Creating your ID' : 'Create WOLVSTREET ID'}</button>
      </form>
      <div className="ws-auth-aside">
        <p>Already have a WOLVSTREET ID?</p>
        <TextLink to="/auth/sign-in">Sign in</TextLink>
      </div>
    </section>
  )
}
