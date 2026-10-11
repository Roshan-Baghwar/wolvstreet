import { Link, useParams } from 'react-router-dom'
import { AppButtonLink, TextLink } from '../components/actions/Actions'
import { instantLabel, needsPolicy, paragraphs, registrationState, timezoneLabel } from '../components/academy/eventDetail'
import { deliveryLabel, eventTypeLabel, eventWhen } from '../components/home/eventFormat'
import { parseInstant } from '../api/academy'
import { EVENT_PAGE as COPY } from '../content/academy'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { policyAvailability, useParticipationPolicy } from '../hooks/useParticipationPolicy'
import { usePublicEvent } from '../hooks/usePublicEvent'
import { registrationEntry } from '../intent/returnIntent'
import './AcademyEvent.css'

// An Academy event (UX specification §14.1, "Event: decide"): what it is,
// when it is in its own timezone, its sessions, and its registration state.
// Only fields of the backend's PublicEvent are shown. The record arrives
// after the route has mounted, so it takes no [data-reveal]: useReveal only
// observes what is present on arrival, and would leave it hidden.
export default function AcademyEvent() {
  const { slug } = useParams()
  return <EventView key={slug} slug={slug} />
}

// Policy discovery is asked at most once, and only when its answer can change
// what is shown: a covered event that is not open yet and has a future
// opening date (Academy spec §9.9; Issue #106 F1).
export function EventView({ slug }) {
  const { status, event, retry } = usePublicEvent(slug)
  const policy = useParticipationPolicy({ enabled: status === 'ready' && needsPolicy(event) })
  return <EventPage status={status} event={event} retry={retry} policy={policyAvailability(policy.status)} />
}

export function EventPage({ status, event, retry, now, policy }) {
  useDocumentTitle(status === 'ready' ? event.title : status === 'not-found' ? COPY.notFoundTitle : 'Academy event')
  if (status !== 'ready') {
    return (
      <section className="ws-section ws-event-page" aria-labelledby="page-title">
        <BackLink />
        <div className="ws-event-head" aria-live="polite" aria-busy={status === 'loading'}>
          <p className="ws-info">Academy</p>
          <h1 id="page-title">{status === 'not-found' ? COPY.notFoundTitle : 'Academy event'}</h1>
          {status === 'loading' && <p className="ws-info ws-event-state">{COPY.loading}</p>}
          {status === 'not-found' && <p className="ws-event-lead">{COPY.notFound}</p>}
          {status === 'error' && <p className="ws-event-lead">{COPY.error}</p>}
          <div className="ws-event-recover">
            {status === 'error' && retry && <button type="button" className="ws-text-link" onClick={retry}><span>{COPY.retry}</span></button>}
            {status !== 'loading' && <TextLink to="/academy">{COPY.otherEvents}</TextLink>}
          </div>
        </div>
      </section>
    )
  }

  const when = eventWhen(event)
  const state = registrationState(event, { now, policy })
  const kind = [eventTypeLabel(event.event_type), deliveryLabel(event.delivery_mode)].filter(Boolean).join(' · ')
  const about = paragraphs(event.description)
  const sessions = Array.isArray(event.sessions) ? event.sessions : []
  // A lone untitled session only repeats the event's own date and delivery.
  const showSessions = sessions.length > 1 || sessions.some(s => s.title || s.description || s.venue_name || s.venue_address || s.status === 'cancelled')
  const facts = [
    ['Date', when ? <time key="date" dateTime={when.iso}>{when.date}</time> : 'Schedule to be announced'],
    when && ['Time', when.time],
    ['Timezone', timezoneLabel(event.timezone, parseInstant(event.starts_at) || undefined)],
    ['Format', eventTypeLabel(event.event_type)],
    ['Delivery', deliveryLabel(event.delivery_mode)],
    state.action && event.registration_closes_at && ['Registration closes', instantLabel(event.registration_closes_at, event.timezone)],
  ].filter(Boolean)

  return (
    <article className="ws-section ws-event-page" aria-labelledby="page-title">
      <BackLink />
      <header className="ws-event-head">
        <p className="ws-info">Academy · {kind}</p>
        <h1 id="page-title">{event.title}</h1>
        <p className="ws-info ws-event-state"><span className="ws-visually-hidden">Registration: </span>{state.label}</p>
        {event.summary && <p className="ws-event-lead">{event.summary}</p>}
      </header>

      <div className="ws-event-grid">
        <div className="ws-event-aside">
          <dl className="ws-facts ws-ledger ws-event-facts">
            {facts.map(([term, value]) => <div key={term}><dt className="ws-info">{term}</dt><dd>{value}</dd></div>)}
          </dl>
          <p className="ws-event-zone-note ws-info">{COPY.timezoneNote}</p>
          <section className={`ws-event-register ws-event-register-${state.kind}`} aria-labelledby="event-register-title">
            <h2 className="ws-event-section-title" id="event-register-title">{COPY.registrationTitle}</h2>
            <p className="ws-event-register-state">{state.label}</p>
            <p className="ws-event-register-note">{state.note}</p>
            {state.action ? (
              <>
                <AppButtonLink to={registrationEntry(event.slug)} aria-describedby="event-account-note">
                  <span>{state.action}<span className="ws-visually-hidden"> for {event.title}</span></span><span aria-hidden="true">→</span>
                </AppButtonLink>
                <p className="ws-event-register-note" id="event-account-note">{COPY.accountNote}</p>
              </>
            ) : (
              <TextLink to="/academy">{COPY.otherEvents}</TextLink>
            )}
          </section>
        </div>
        <div className="ws-event-content">
          {about.length > 0 && (
            <section aria-labelledby="event-about-title">
              <h2 className="ws-event-section-title" id="event-about-title">{COPY.aboutTitle}</h2>
              <div className="ws-event-prose">{about.map(text => <p key={text}>{text}</p>)}</div>
            </section>
          )}
          {showSessions && (
            <section aria-labelledby="event-sessions-title">
              <h2 className="ws-event-section-title" id="event-sessions-title">{COPY.sessionsTitle}</h2>
              <ol className="ws-event-sessions">
                {sessions.map((session, i) => <SessionRow key={session.id} session={session} index={i} event={event} />)}
              </ol>
            </section>
          )}
        </div>
      </div>
    </article>
  )
}

function SessionRow({ session, index, event }) {
  const when = eventWhen({ ...session, timezone: session.timezone || event.timezone })
  const cancelled = session.status === 'cancelled'
  const venue = [session.venue_name, session.venue_address].filter(Boolean).join(', ')
  return (
    <li className={`ws-event-session${cancelled ? ' is-cancelled' : ''}`}>
      <p className="ws-info" aria-hidden="true">{String(index + 1).padStart(2, '0')}</p>
      <div>
        <h3>{session.title || `Session ${index + 1}`}</h3>
        {when && <p className="ws-event-session-when"><time dateTime={when.iso}>{when.date}</time> · {when.time}</p>}
        <p className="ws-info">
          {deliveryLabel(session.delivery_mode)}
          {cancelled && <> · Cancelled</>}
        </p>
        {venue && <p className="ws-event-session-venue">{venue}</p>}
        {cancelled && session.cancellation_reason && <p className="ws-event-session-note">{session.cancellation_reason}</p>}
        {session.description && <p className="ws-event-session-note">{session.description}</p>}
      </div>
    </li>
  )
}

function BackLink() {
  return (
    <Link className="ws-text-link ws-event-back" to="/academy">
      <span><span aria-hidden="true">←</span> {COPY.back}</span>
    </Link>
  )
}
