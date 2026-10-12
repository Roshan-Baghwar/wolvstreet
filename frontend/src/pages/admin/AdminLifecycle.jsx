import { useEffect, useId, useRef, useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { cancelAdminEvent, completeAdminEvent, publishAdminEvent } from '../../api/academyAdmin'
import { adminFailure } from '../../components/admin/adminEvents'
import {
  ACTION_STATES, cancelConsequences, COMPLETE_CONSEQUENCES, lifecycleActions, lifecycleRefusal, PUBLISH_STATEMENT, publishChecklist,
  unknownZoneWarning,
} from '../../components/admin/adminLifecycle'
import { FormMessage, TextAreaField } from '../../components/forms/Form'
import { useFocusReturn } from '../../hooks/useFocusReturn'
import { useParticipationPolicy } from '../../hooks/useParticipationPolicy'

// The event's lifecycle actions on its admin page (Milestone B-2b, Issue
// #106): Publish for a draft; Mark event completed and Cancel event for a
// published event; nothing for a cancelled or completed one. What is
// offered comes from the page's one sessions read, and only once it has
// loaded: a sessions read that is loading or failed offers nothing. Each
// action is confirmed in an inline panel and sent once, never repeated by
// itself; the server decides, and its refusals are stated with a way to
// reload. Dismissing a panel ("Keep as it is") returns focus to the button
// that opened it (F-3).
export default function EventLifecycle({ event, sessions, onDone, onReload }) {
  const [confirming, setConfirming] = useState(null) // 'publish' | 'cancel' | 'complete'
  const title = useRef(null)
  const { trigger, returnTo } = useFocusReturn(confirming !== null, title)
  const actions = lifecycleActions(event, sessions)
  const dismiss = () => { returnTo(confirming); setConfirming(null) }
  return (
    <section className="ws-admin-lifecycle" aria-labelledby="lifecycle-title" aria-busy={actions.kind === 'checking' ? true : undefined}>
      <h2 id="lifecycle-title" ref={title} tabIndex={-1}>Event actions</h2>
      {actions.kind === 'read-only' && <p className="ws-auth-line">{ACTION_STATES['read-only'][event.status]}</p>}
      {actions.kind === 'checking' && <p className="ws-info">{ACTION_STATES.checking}</p>}
      {actions.kind === 'sessions-error' && (
        <div>
          <p className="ws-auth-line">{ACTION_STATES['sessions-error']}</p>
          <button type="button" className="ws-text-link" onClick={sessions.reload}><span>Try again</span></button>
        </div>
      )}
      {actions.kind === 'draft' && !confirming && (
        <div className="ws-admin-actions">
          <Action id="publish" label="Publish event" state={actions.publish} onClick={() => setConfirming('publish')} buttonRef={trigger('publish')} />
        </div>
      )}
      {actions.kind === 'published' && !confirming && (
        <div className="ws-admin-actions">
          <Action id="complete" label="Mark event completed" state={actions.complete} onClick={() => setConfirming('complete')} buttonRef={trigger('complete')} secondary />
          <Action id="cancel" label="Cancel event" state={actions.cancel} onClick={() => setConfirming('cancel')} buttonRef={trigger('cancel')} secondary />
        </div>
      )}
      {confirming && (
        <LifecycleConfirm
          kind={confirming} event={event} scheduled={actions.scheduled ?? 0}
          onClose={dismiss} onDone={onDone} onReload={onReload}
        />
      )}
    </section>
  )
}

function Action({ id, label, state, onClick, buttonRef, secondary = false }) {
  const reasonId = `lifecycle-${id}-reason`
  return (
    <div className="ws-admin-action">
      <button
        type="button" ref={buttonRef} className={`ws-button${secondary ? ' ws-button-secondary' : ''}`} onClick={onClick}
        disabled={!state.enabled} aria-describedby={state.reason ? reasonId : undefined}
      >
        {label}
      </button>
      {state.reason && <p className="ws-field-hint" id={reasonId}>{state.reason}</p>}
    </div>
  )
}

const TITLES = { publish: 'Publish this event?', cancel: 'Cancel this event?', complete: 'Mark this event completed?' }
const CONFIRM = { publish: 'Publish event', cancel: 'Cancel event', complete: 'Mark event completed' }
const DONE = { publish: 'published', cancel: 'cancelled', complete: 'completed' }

export function LifecycleConfirm({ kind, event, scheduled, onClose, onDone, onReload }) {
  const id = useId()
  const { onAccessLost } = useOutletContext() ?? { onAccessLost: () => false }
  const heading = useRef(null)
  const summary = useRef(null)
  const [reason, setReason] = useState('')
  const [reasonError, setReasonError] = useState(null)
  const [failure, setFailure] = useState(null) // { message, reload }
  const [attempt, setAttempt] = useState(0)
  const [pending, setPending] = useState(false)

  useEffect(() => { heading.current?.focus() }, [])
  useEffect(() => { if (failure) summary.current?.focus() }, [failure, attempt])

  const fail = refusal => {
    setFailure(refusal)
    setAttempt(value => value + 1)
  }

  const onSubmit = async submitted => {
    submitted.preventDefault()
    if (pending) return
    setReasonError(null)
    const text = reason.trim()
    if (kind === 'cancel' && (!text || text.length > 500)) {
      setReasonError(text ? 'Use 500 characters or fewer.' : 'Enter the reason for cancelling.')
      return fail(lifecycleRefusal('fields', kind))
    }
    setPending(true)
    setFailure(null)
    try {
      if (kind === 'publish') await publishAdminEvent(event.id)
      else if (kind === 'cancel') await cancelAdminEvent(event.id, text)
      else await completeAdminEvent(event.id)
    } catch (error) {
      setPending(false)
      const failureKind = adminFailure(error)
      if (onAccessLost(failureKind)) return
      const refusal = lifecycleRefusal(failureKind, kind)
      if (refusal.field) setReasonError(error.fields?.reason ?? 'Enter the reason for cancelling, up to 500 characters.')
      return fail(refusal)
    }
    onDone(DONE[kind])
  }

  return (
    <form className="ws-form ws-admin-confirm" onSubmit={onSubmit} noValidate aria-labelledby={`${id}-title`}>
      <h3 id={`${id}-title`} ref={heading} tabIndex={-1}>{TITLES[kind]}</h3>
      {kind === 'publish' && <PublishFacts event={event} />}
      {kind === 'cancel' && <ul className="ws-admin-consequences">{cancelConsequences(scheduled).map(line => <li key={line}>{line}</li>)}</ul>}
      {kind === 'complete' && <ul className="ws-admin-consequences">{COMPLETE_CONSEQUENCES.map(line => <li key={line}>{line}</li>)}</ul>}
      <FormMessage failure={failure} messageRef={summary} />
      {failure?.reload && <button type="button" className="ws-text-link" onClick={onReload}><span>Reload the event</span></button>}
      {kind === 'cancel' && (
        <TextAreaField
          id={`${id}-reason`} name="reason" label="Reason" value={reason} rows={3} maxLength={500} required error={reasonError}
          hint="Required, 1–500 characters. It is shown publicly on the event page and with each session it cancels."
          onChange={change => setReason(change.target.value)}
        />
      )}
      <div className="ws-admin-actions">
        <button type="submit" className="ws-button" disabled={pending} aria-busy={pending}>{pending ? 'Sending' : CONFIRM[kind]}</button>
        <button type="button" className="ws-text-link" onClick={onClose} disabled={pending}><span>Keep as it is</span></button>
      </div>
    </form>
  )
}

// The publish panel's facts: the event's consequences, then registration's
// prerequisites from the event's fields and a snapshot of the policy state,
// read once when the panel opens. That read is information only: it never
// blocks, delays or repeats the publish request.
function PublishFacts({ event }) {
  const policy = useParticipationPolicy()
  const warning = unknownZoneWarning(event)
  return (
    <>
      <ul className="ws-admin-consequences">
        <li>The event becomes public at /academy/events/{event.slug}, with its sessions.</li>
        <li>Its slug and timezone become fixed. There is no unpublish.</li>
      </ul>
      {warning && <p className="ws-auth-status">{warning}</p>}
      <dl className="ws-admin-session-facts ws-admin-checklist" aria-label="Registration prerequisites">
        {publishChecklist(event, policy.status).map(([term, value]) => <div key={term}><dt className="ws-info">{term}</dt><dd>{value}</dd></div>)}
      </dl>
      <p><strong>{PUBLISH_STATEMENT}</strong></p>
    </>
  )
}
