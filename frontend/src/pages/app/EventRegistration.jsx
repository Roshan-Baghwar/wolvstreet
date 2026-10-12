import { useCallback, useEffect, useId, useRef, useState } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router-dom'
import { registerForEvent } from '../../api/academy'
import { ButtonLink, TextLink } from '../../components/actions/Actions'
import { EventContext } from '../../components/academy/EventContext'
import { registrationState } from '../../components/academy/eventDetail'
import { canConfirm, confirmLabel, existingRegistration, registrationRefusal, registrationResult } from '../../components/academy/registration'
import { eventWhen } from '../../components/home/eventFormat'
import { Consent, FormMessage } from '../../components/forms/Form'
import { participationPolicyContent } from '../../content/academyParticipationPolicy'
import { useDocumentTitle } from '../../hooks/useDocumentTitle'
import { useMyRegistrations } from '../../hooks/useMyRegistrations'
import { policyAvailability, useParticipationPolicy } from '../../hooks/useParticipationPolicy'
import { usePublicEvent } from '../../hooks/usePublicEvent'
import { isEventSlug, parseIntentEntry, registrationEntry, returnIntent } from '../../intent/returnIntent'
import { useDropEventIntent } from '../../intent/useDropEventIntent'
import { SessionPending, SessionUnavailable } from '../../session/RequireSession'
import { ANONYMOUS, AUTHENTICATED, UNAVAILABLE } from '../../session/sessionModel'
import { useSession } from '../../session/useSession'
import './Auth.css'

// /my-academy/register/:slug (Issue #106 Slice D-b): the Academy
// event-registration destination that an academy.event.register intent (D-18)
// resumes to. Anonymous visitors get the bridge: the event in context and two
// equal choices, Sign in and Create a WOLVSTREET account (UX §13.2), only
// while the event can be registered for (F-1); otherwise its state. Signed in,
// the page re-reads the event, the published participation policy and the
// caller's registrations, and registers only on an explicit confirmation of
// the wording shown, ticked for exactly that version (Academy spec §9.9).
// Account creation, verification, sign-in and resuming never register anyone.
export default function EventRegistration() {
  const { slug } = useParams()
  return <RegistrationJourney key={slug} slug={slug} />
}

function RegistrationJourney({ slug }) {
  useDocumentTitle('Register for an Academy event')
  const { status, refresh } = useSession()
  const [sessionEnded, setSessionEnded] = useState(false)
  const onSessionEnded = useCallback(() => { setSessionEnded(true); refresh() }, [refresh])
  if (!isEventSlug(slug)) return <EventUnavailable />
  if (status === ANONYMOUS) return <RegistrationBridge slug={slug} sessionEnded={sessionEnded} />
  if (status === UNAVAILABLE) return <SessionUnavailable retry={refresh} />
  if (status !== AUTHENTICATED) return <SessionPending />
  return <RegistrationDestination slug={slug} onSessionEnded={onSessionEnded} />
}

function Heading({ children, headingRef }) {
  return (
    <div className="ws-auth-head">
      <p className="ws-info">Academy</p>
      <h1 id="page-title" ref={headingRef} tabIndex={headingRef ? -1 : undefined}>{children}</h1>
    </div>
  )
}

export function EventUnavailable() {
  return (
    <section className="ws-section ws-auth" aria-labelledby="page-title">
      <Heading>This event isn’t available</Heading>
      <p className="ws-auth-line">It may have been removed, or the address may be wrong.</p>
      <div className="ws-auth-aside"><TextLink to="/academy">See other Academy events</TextLink></div>
    </section>
  )
}

// R-1: the bridge. Both choices are intent-bearing entries for this event, so
// they keep the context whether or not this browser still holds the intent.
// F-1 (Issue #106): they are offered only while the live event could be
// confirmed (canConfirm, the same rule as the public Register action and the
// destination's form); the server still decides at registration. Otherwise
// the page states why and the event's intent is dropped: it cannot lead
// anywhere. General sign-in stays at /auth/sign-in, outside this bridge.
export function RegistrationBridge({ slug, sessionEnded = false }) {
  return <EventBridge slug={slug} sessionEnded={sessionEnded} loaded={usePublicEvent(slug)} />
}

// The bridge for a loaded event: `loaded` is usePublicEvent()'s state.
export function EventBridge({ slug, sessionEnded = false, loaded }) {
  const { status, event, retry } = loaded
  const navigate = useNavigate()
  const eligible = status === 'ready' && canConfirm(event)
  useDropEventIntent(slug, status === 'not-found' || (status === 'ready' && !eligible))

  if (status === 'loading') return <Loading />
  if (status === 'not-found') return <EventUnavailable />
  if (status === 'error') return <LoadFailed onRetry={retry} line="The event could not be loaded, so registration cannot continue. Nothing has been changed." />
  if (!eligible) return <EventState event={event} state={registrationState(event)} />

  const onCancel = () => {
    returnIntent.cancel()
    navigate(`/academy/events/${slug}`)
  }
  return (
    <section className="ws-section ws-auth" aria-labelledby="page-title">
      <Heading>Continue with WOLVSTREET</Heading>
      <EventContext event={event} slug={slug} onCancel={onCancel} />
      {sessionEnded && <p className="ws-auth-status" role="status">Your session has ended. Nothing was registered. Sign in to continue.</p>}
      <p className="ws-auth-line">Registering for an Academy event uses your WOLVSTREET account. One account works across WOLVSTREET.</p>
      <div className="ws-bridge-choices">
        <ButtonLink to={registrationEntry(slug, '/auth/sign-in')}>Sign in</ButtonLink>
        <ButtonLink to={registrationEntry(slug, '/auth/register')} className="ws-button-secondary">Create a WOLVSTREET account</ButtonLink>
      </div>
      <p className="ws-auth-line">You confirm your registration on this page after signing in. Creating an account or verifying your email address does not register you.</p>
    </section>
  )
}

function RegistrationDestination({ slug, onSessionEnded }) {
  const event = usePublicEvent(slug)
  const mine = useMyRegistrations()
  const policy = useParticipationPolicy()
  const [result, setResult] = useState(null)
  const [blocked, setBlocked] = useState(null) // 'unavailable' | 'restricted': sticky, no form
  const [notice, setNotice] = useState(null)

  useEffect(() => { if (mine.status === 'session-ended') onSessionEnded() }, [mine.status, onSessionEnded])

  if (event.status === 'loading' || mine.status === 'loading') return <Loading />
  if (event.status === 'not-found') return <EventUnavailable />
  if (event.status === 'error' || mine.status === 'error') {
    return <LoadFailed onRetry={() => { if (event.status === 'error') event.retry(); if (mine.status === 'error') mine.reload() }} />
  }
  if (mine.status !== 'ready') return <Loading />
  if (result) return <Outcome event={event.event} registration={result} />

  const live = event.event
  const state = registrationState(live, { policy: policyAvailability(policy.status) })
  if (state.kind === 'cancelled' || state.kind === 'past') return <EventState event={live} state={state} />
  const existing = existingRegistration(mine.registrations, live.id)
  if (existing.kind === 'active') return <Outcome event={live} registration={existing.registration} already />
  if (blocked) return <Blocked event={live} kind={blocked} />
  if (!canConfirm(live)) return <EventState event={live} state={state} notice={notice} />

  return (
    <Confirmation
      key={live.id}
      event={live}
      policy={policy}
      reRegistering={existing.kind === 'cancelled'}
      notice={notice}
      onRegistered={registration => { setNotice(null); setResult(registration) }}
      onRefused={refusal => {
        if (refusal.kind === 'session-ended') return onSessionEnded()
        if (refusal.kind === 'unavailable' || refusal.kind === 'restricted') return setBlocked(refusal.kind)
        setNotice(refusal.message)
        event.retry()
      }}
    />
  )
}

export function Loading() {
  return (
    <section className="ws-section ws-auth" aria-busy="true">
      <p className="ws-info">Loading the event.</p>
    </section>
  )
}

export function LoadFailed({ onRetry, line = 'The event or your registrations could not be loaded, so registration cannot continue. Nothing has been changed.' }) {
  return (
    <section className="ws-section ws-auth" aria-labelledby="page-title">
      <Heading>Not available</Heading>
      <p className="ws-auth-line">{line}</p>
      <button type="button" className="ws-text-link" onClick={onRetry}><span>Try again</span></button>
    </section>
  )
}

// R-4: an event that cannot be registered for now, stated as its state.
export function EventState({ event, state, notice }) {
  return (
    <section className="ws-section ws-auth" aria-labelledby="page-title">
      <Heading>{state.label}</Heading>
      <EventContext event={event} />
      {notice && <p className="ws-auth-status" role="status">{notice}</p>}
      <p className="ws-auth-line">{state.note}</p>
      <div className="ws-auth-aside">
        <TextLink to={`/academy/events/${event.slug}`}>View the event</TextLink>
        <TextLink to="/academy">See other Academy events</TextLink>
      </div>
    </section>
  )
}

// O-4, O-8: registration cannot go ahead, whatever the event's state.
function Blocked({ event, kind }) {
  const restricted = kind === 'restricted'
  return (
    <section className="ws-section ws-auth" aria-labelledby="page-title">
      <Heading>{restricted ? 'Registration not possible' : 'Registration not available'}</Heading>
      <EventContext event={event} />
      <p className="ws-auth-status" role="status">{restricted ? 'Your Academy participation is currently restricted. Contact us.' : 'Registration isn’t available right now.'}</p>
      <div className="ws-auth-aside"><TextLink to="/academy">See other Academy events</TextLink></div>
    </section>
  )
}

// O-1, O-2, R-5: the registration as the API returned it. Focus moves to the
// heading once per distinct outcome (A-4).
function Outcome({ event, registration, already = false }) {
  const heading = useRef(null)
  const words = registrationResult(registration)
  const outcomeKey = `${registration.id}:${registration.status}`
  useEffect(() => { heading.current?.focus() }, [outcomeKey])
  return (
    <section className="ws-section ws-auth" aria-labelledby="page-title">
      <Heading headingRef={heading}>{words?.title ?? 'Registration'}</Heading>
      <EventContext event={event} />
      <p className="ws-auth-line" role="status">
        {already ? `You are already registered for this event. ${words?.line ?? ''}` : words?.line}
      </p>
      <div className="ws-auth-aside">
        <TextLink to={`/academy/events/${event.slug}`}>View the event</TextLink>
        <TextLink to="/academy">See other Academy events</TextLink>
      </div>
    </section>
  )
}

// R-7, R-8, V-1, V-2, P-3, P-4, P-5: the wording for exactly the discovered
// version and an unticked acknowledgement. The tick belongs to the version it
// was given for, so any change of version unticks it; nothing can be
// submitted while the policy or the event is being read again, or for an
// unknown version.
export function Confirmation({ event, policy, reRegistering = false, notice, onRegistered, onRefused, submit = registerForEvent }) {
  const id = useId()
  const { search } = useLocation()
  const [tickedFor, setTickedFor] = useState(null)
  const [pending, setPending] = useState(false)
  const [failure, setFailure] = useState(null)
  const [attempt, setAttempt] = useState(0)
  const [changed, setChanged] = useState(null) // O-3, announced once and kept through the reload
  const message = useRef(null)
  const shellNotice = changed ?? notice
  const version = policy.status === 'ready' ? policy.policy.version : null
  const content = participationPolicyContent(version)
  const ticked = content !== null && tickedFor === version

  // I-3: this is where the intent arrives. It is consumed once the policy has
  // been read, whatever the answer (known wording, an unknown or unpublished
  // version, a failure), so a stale intent cannot resume here later; only for
  // this event, and not while the entry hook may still be writing it.
  const settled = policy.status !== 'loading' && policy.status !== 'idle'
  useEffect(() => {
    if (!settled || parseIntentEntry(search).present) return
    const intent = returnIntent.read()
    if (intent?.kind === 'academy.event.register' && intent.params.slug === event.slug) returnIntent.consume()
  }, [settled, search, event.slug])

  useEffect(() => { if (failure) message.current?.focus() }, [failure, attempt])

  const summary = <ConfirmSummary event={event} reRegistering={reRegistering} />
  if (policy.status === 'loading' || policy.status === 'idle') {
    return <ConfirmShell summary={summary} notice={shellNotice}><p className="ws-info" aria-busy="true">Loading the participation information.</p></ConfirmShell>
  }
  if (policy.status === 'unavailable' || (policy.status === 'ready' && content === null)) {
    // O-4, P-3: no published version, or one this page does not know. No wording, no form.
    return <ConfirmShell summary={summary}><p className="ws-auth-status">Registration isn’t available right now.</p><TextLink to="/academy">See other Academy events</TextLink></ConfirmShell>
  }
  if (policy.status === 'error') {
    return (
      <ConfirmShell summary={summary} notice={shellNotice}>
        <div className="ws-auth-status">
          <p>The participation information could not be loaded, so registration cannot continue.</p>
          <button type="button" className="ws-text-link" onClick={policy.reload}><span>Try again</span></button>
        </div>
      </ConfirmShell>
    )
  }

  const onSubmit = async submitEvent => {
    submitEvent.preventDefault()
    if (!ticked || pending) return
    const shown = version // P-5: the version submitted is the one rendered
    setPending(true)
    setFailure(null)
    setChanged(null)
    let registration
    try {
      registration = await submit({ eventId: event.id, participationPolicyVersion: shown })
    } catch (error) {
      const refusal = registrationRefusal(error)
      setPending(false)
      if (refusal.kind === 'mismatch') {
        setTickedFor(null)
        setChanged(refusal.message)
        policy.reload()
        return
      }
      if (refusal.kind === 'failed') {
        setFailure({ message: refusal.message, fields: {}, retryAfter: null })
        setAttempt(value => value + 1)
        return
      }
      onRefused(refusal)
      return
    }
    setPending(false)
    onRegistered(registration)
  }

  const reason = pending ? null : ticked ? null : 'Tick the box to confirm you have read the information above.'
  return (
    <ConfirmShell summary={summary} notice={shellNotice}>
      <FormMessage failure={failure} messageRef={message} />
      <section className="ws-policy" aria-labelledby={`${id}-policy`}>
        {content.draft && <p className="ws-policy-draft" role="note">{content.notice}</p>}
        <h2 id={`${id}-policy`}>{content.title}</h2>
        {content.paragraphs.map(text => <p key={text}>{text}</p>)}
      </section>
      <form className="ws-form" onSubmit={onSubmit} aria-busy={pending}>
        <Consent id={`${id}-ack`} name="acknowledge" checked={ticked} disabled={pending}
          onChange={change => setTickedFor(change.target.checked ? version : null)}>
          {content.checkboxLabel}
        </Consent>
        {reason && <p className="ws-field-hint" id={`${id}-reason`}>{reason}</p>}
        <button type="submit" className="ws-button" disabled={!ticked || pending} aria-describedby={reason ? `${id}-reason` : undefined}>
          {pending ? 'Registering' : confirmLabel(event)}
        </button>
      </form>
    </ConfirmShell>
  )
}

function ConfirmShell({ summary, notice, children }) {
  return (
    <section className="ws-section ws-auth" aria-labelledby="page-title">
      <Heading>Confirm your registration</Heading>
      {summary}
      {notice && <p className="ws-auth-status" role="status">{notice}</p>}
      {children}
    </section>
  )
}

// The event as it is now: schedule in its own timezone, delivery, and that it is free.
function ConfirmSummary({ event, reRegistering }) {
  const sessions = (Array.isArray(event.sessions) ? event.sessions : []).filter(s => s.status !== 'cancelled')
  return (
    <>
      <EventContext event={event} />
      {reRegistering && <p className="ws-auth-line">Your earlier registration for this event was cancelled. You can register again.</p>}
      {sessions.length > 1 && (
        <ol className="ws-confirm-sessions" aria-label="Sessions">
          {sessions.map((session, i) => {
            const when = eventWhen({ ...session, timezone: session.timezone || event.timezone })
            return <li key={session.id}>{session.title || `Session ${i + 1}`}{when && ` · ${when.date} · ${when.time}`}</li>
          })}
        </ol>
      )}
      <p className="ws-auth-line">{event.capacity_state === 'waitlist' ? 'All places are taken; you can join the waitlist. ' : ''}Registration is free.</p>
    </>
  )
}
