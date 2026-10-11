import { useEffect, useId, useRef, useState } from 'react'
import { useLocation, useOutletContext } from 'react-router-dom'
import { cancelEventSession, completeEventSession, listEventSessions } from '../../api/academyAdmin'
import { ButtonLink } from '../../components/actions/Actions'
import { instantLabel } from '../../components/academy/eventDetail'
import { adminFailure, deliveryName, isEditable, SAVE_MESSAGES } from '../../components/admin/adminEvents'
import { endsInFuture, entryZone, entryZoneKnown, SESSION_DONE, sessionEditable, sessionStatusName, sessionWhen } from '../../components/admin/adminSessions'
import { FormMessage, TextAreaField } from '../../components/forms/Form'
import { useAdminRead } from '../../hooks/useAdminRead'

// The event's sessions on its admin page (Milestone B-2a): every session with
// its times in its entry zone, and, while the event is a draft or published,
// Add session, Edit, and the two session actions. Cancelling or completing
// a session is confirmed in an inline panel and sent once; cancelling a
// session never cancels the event. Event lifecycle actions are B-2b.
export default function EventSessions({ event }) {
  const { state } = useLocation()
  const [round, setRound] = useState(0)
  const [done, setDone] = useState(SESSION_DONE[state?.session] ?? null)
  const onDone = kind => { setDone(SESSION_DONE[kind] ?? null); setRound(value => value + 1) }
  return <SessionList key={round} event={event} done={done} onDone={onDone} onReload={() => { setDone(null); setRound(value => value + 1) }} />
}

function SessionList({ event, done, onDone, onReload }) {
  const sessions = useAdminRead(signal => listEventSessions(event.id, { signal }))
  const heading = useRef(null)
  useEffect(() => { if (done && sessions.status === 'ready') heading.current?.focus() }, [done, sessions.status])
  const editable = isEditable(event)
  return (
    <section className="ws-admin-sessions" aria-labelledby="sessions-title" aria-busy={sessions.status === 'loading' ? true : undefined}>
      <div className="ws-admin-head">
        <h2 id="sessions-title" ref={heading} tabIndex={-1}>Sessions</h2>
        {editable && <ButtonLink to={`/admin/academy/events/${event.id}/sessions/new`} className="ws-button-secondary">Add session</ButtonLink>}
      </div>
      {done && sessions.status === 'ready' && <p className="ws-auth-status" role="status">{done}</p>}
      {sessions.status === 'loading' && <p className="ws-info">Loading the sessions.</p>}
      {(sessions.status === 'error' || sessions.status === 'not-found') && (
        <div>
          <p className="ws-auth-line">The sessions could not be loaded. Nothing has been changed.</p>
          <button type="button" className="ws-text-link" onClick={sessions.reload}><span>Try again</span></button>
        </div>
      )}
      {sessions.status === 'ready' && (sessions.data.length === 0
        ? <p className="ws-auth-line">No sessions yet.</p>
        : (
          <ol className="ws-admin-session-list ws-ledger">
            {sessions.data.map((session, index) => (
              <SessionItem key={session.id} session={session} event={event} index={index} onDone={onDone} onReload={onReload} />
            ))}
          </ol>
        ))}
    </section>
  )
}

function SessionItem({ session, event, index, onDone, onReload }) {
  const [confirming, setConfirming] = useState(null) // 'cancel' | 'complete'
  const name = session.title || `Session ${index + 1}`
  const actions = sessionEditable(session, event)
  const zone = entryZone(session, event)
  const facts = [
    ['Status', sessionStatusName(session.status)],
    ['Delivery', deliveryName(session.delivery_mode)],
    session.sequence != null && ['Sequence', String(session.sequence)],
    session.timezone && ['Own timezone', session.timezone],
    session.venue_name && ['Venue', session.venue_name],
    session.venue_address && ['Venue address', session.venue_address],
    session.join_url && ['Join link', session.join_url],
    session.join_instructions && ['Join instructions', session.join_instructions],
    session.cancellation_reason && ['Cancellation reason', session.cancellation_reason],
  ].filter(Boolean)
  return (
    <li className="ws-admin-session">
      <h3>{name}</h3>
      <p className="ws-admin-when">{sessionWhen(session, event)}</p>
      <p className="ws-info">
        {entryZoneKnown(session, event) ? `Times in ${zone}` : `Times shown in UTC: ${zone} isn’t a timezone this browser knows`}
      </p>
      <dl className="ws-admin-session-facts">
        {facts.map(([term, value]) => <div key={term}><dt className="ws-info">{term}</dt><dd>{value}</dd></div>)}
      </dl>
      {actions && !confirming && (
        <div className="ws-admin-actions">
          <ButtonLink to={`/admin/academy/sessions/${session.id}/edit`} className="ws-button-secondary" aria-label={`Edit ${name}`}>Edit</ButtonLink>
          {session.status === 'scheduled' && (
            <>
              <button type="button" className="ws-text-link" onClick={() => setConfirming('complete')} aria-label={`Mark ${name} completed`}><span>Mark completed</span></button>
              <button type="button" className="ws-text-link" onClick={() => setConfirming('cancel')} aria-label={`Cancel ${name}`}><span>Cancel session</span></button>
            </>
          )}
        </div>
      )}
      {confirming && (
        <SessionConfirm
          kind={confirming} session={session} event={event} name={name}
          onClose={() => setConfirming(null)} onDone={onDone} onReload={onReload}
        />
      )}
    </li>
  )
}

// The confirmation of one session action: what it does, a reason when one is
// needed, one request, never retried. An unknown outcome offers a reload.
export function SessionConfirm({ kind, session, event, name, onClose, onDone, onReload, send }) {
  const id = useId()
  const { onAccessLost } = useOutletContext() ?? { onAccessLost: () => false }
  const heading = useRef(null)
  const summary = useRef(null)
  const [reason, setReason] = useState('')
  const [error, setError] = useState(null)
  const [failure, setFailure] = useState(null)
  const [attempt, setAttempt] = useState(0)
  const [pending, setPending] = useState(false)
  const cancelling = kind === 'cancel'
  const zone = entryZone(session, event)

  useEffect(() => { heading.current?.focus() }, [])
  useEffect(() => { if (failure) summary.current?.focus() }, [failure, attempt])

  const fail = (failureKind, message = SAVE_MESSAGES[failureKind]) => {
    setFailure({ kind: failureKind, message })
    setAttempt(value => value + 1)
  }

  const onSubmit = async submitted => {
    submitted.preventDefault()
    if (pending) return
    setError(null)
    if (cancelling) {
      const text = reason.trim()
      if (!text) { setError('Enter the reason for cancelling.'); return fail('fields') }
      if (text.length > 500) { setError('Use 500 characters or fewer.'); return fail('fields') }
    }
    setPending(true)
    setFailure(null)
    try {
      const request = send ?? (cancelling ? () => cancelEventSession(session.id, reason.trim()) : () => completeEventSession(session.id))
      await request()
    } catch (caught) {
      setPending(false)
      const failureKind = adminFailure(caught)
      if (onAccessLost(failureKind)) return
      if (failureKind === 'invalid-cancellation' || failureKind === 'fields') setError(caught.fields?.reason ?? 'Enter the reason for cancelling, up to 500 characters.')
      return fail(failureKind)
    }
    onDone(cancelling ? 'cancelled' : 'completed')
  }

  const early = !cancelling && endsInFuture(session)
  return (
    <form className="ws-form ws-admin-confirm" onSubmit={onSubmit} noValidate aria-labelledby={`${id}-title`}>
      <h4 id={`${id}-title`} ref={heading} tabIndex={-1}>{cancelling ? `Cancel ${name}?` : `Mark ${name} completed?`}</h4>
      {cancelling ? (
        <p>The session is cancelled with your reason, and this can’t be undone. The event itself is not cancelled and keeps its other sessions. Participants are not notified automatically.</p>
      ) : (
        <>
          {early && (
            <p className="ws-auth-status">
              This session is scheduled to end at {entryZoneKnown(session, event) ? `${instantLabel(session.ends_at, zone)} (${zone})` : `${instantLabel(session.ends_at, 'UTC')}`}. Confirming marks it completed now.
            </p>
          )}
          <p>The session is marked completed, and this can’t be undone. Participants are not notified automatically.</p>
        </>
      )}
      <FormMessage failure={failure} messageRef={summary} />
      {failure && ['unreachable', 'session-transition'].includes(failure.kind) && (
        <button type="button" className="ws-text-link" onClick={onReload}><span>Reload the sessions</span></button>
      )}
      {cancelling && (
        <TextAreaField
          id={`${id}-reason`} name="reason" label="Reason" value={reason} rows={3} maxLength={500} required error={error}
          hint="Required. Up to 500 characters. It is shown with the cancelled session."
          onChange={change => setReason(change.target.value)}
        />
      )}
      <div className="ws-admin-actions">
        <button type="submit" className="ws-button" disabled={pending} aria-busy={pending}>
          {pending ? 'Sending' : cancelling ? 'Cancel session' : 'Mark completed'}
        </button>
        <button type="button" className="ws-text-link" onClick={onClose} disabled={pending}><span>Keep as it is</span></button>
      </div>
    </form>
  )
}
