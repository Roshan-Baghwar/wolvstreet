import { useEffect, useId, useRef, useState } from 'react'
import { useNavigate, useOutletContext, useParams } from 'react-router-dom'
import { createEventSession, getAdminEvent, getEventSession, updateEventSession } from '../../api/academyAdmin'
import { TextLink } from '../../components/actions/Actions'
import { adminFailure, isEditable, isEventId, SAVE_MESSAGES } from '../../components/admin/adminEvents'
import { isZone } from '../../components/admin/eventTime'
import {
  emptySessionForm, entryZone, entryZoneKnown, needsVenue, sessionCreateBody, sessionEditable, sessionFormFromSession, sessionModes, sessionUpdateBody,
  timesEditable, validateSessionForm,
} from '../../components/admin/adminSessions'
import TimeField from '../../components/admin/TimeField'
import { Field, FormMessage, SelectField, TextAreaField } from '../../components/forms/Form'
import { useAdminRead } from '../../hooks/useAdminRead'
import { useDocumentTitle } from '../../hooks/useDocumentTitle'
import { AdminHead, AdminLoadFailed, AdminLoading, AdminNotFound } from './AdminParts'

// /admin/academy/events/:eventId/sessions/new and
// /admin/academy/sessions/:sessionId/edit (Milestone B-2a): one session of a
// draft or published event. Times are entered as they read in the entry zone
// (the session's own timezone, else the event's), named beside each field;
// an edit sends only what changed, and a time only when its field changed
// (a reschedule, while the session is scheduled). Never retried.

const NOT_FOUND = <AdminNotFound line="This session or event does not exist." />

export function AdminSessionCreate() {
  const { eventId } = useParams()
  if (!isEventId(eventId)) return NOT_FOUND
  return <CreateSession key={eventId} eventId={eventId} />
}

function CreateSession({ eventId }) {
  useDocumentTitle('Add a session')
  const navigate = useNavigate()
  const event = useAdminRead(signal => getAdminEvent(eventId, { signal }))
  if (event.status === 'loading') return <AdminLoading what="the event" />
  if (event.status === 'not-found') return NOT_FOUND
  if (event.status !== 'ready') return <AdminLoadFailed what="The event" onRetry={event.reload} />
  const live = event.data
  const back = `/admin/academy/events/${live.id}`
  if (!isEditable(live)) return <ReadOnly title={live.title} back={back} line="Sessions can be added only to a draft or published event." />
  if (!isZone(live.timezone)) {
    return <ReadOnly title={live.title} back={back} line={`This event’s timezone, ${live.timezone}, isn’t one this browser knows, so session times can’t be entered here. Nothing has been changed.`} />
  }
  return (
    <section className="ws-section ws-admin" aria-labelledby="page-title">
      <AdminHead label={live.title}>Add a session</AdminHead>
      <SessionForm event={live} onSaved={() => navigate(back, { replace: true, state: { session: 'created' } })} />
    </section>
  )
}

export function AdminSessionEdit() {
  const { sessionId } = useParams()
  if (!isEventId(sessionId)) return NOT_FOUND
  return <EditSession key={sessionId} sessionId={sessionId} />
}

function EditSession({ sessionId }) {
  useDocumentTitle('Edit a session')
  const session = useAdminRead(signal => getEventSession(sessionId, { signal }))
  if (session.status === 'loading') return <AdminLoading what="the session" />
  if (session.status === 'not-found') return NOT_FOUND
  if (session.status !== 'ready') return <AdminLoadFailed what="The session" onRetry={session.reload} />
  return <EditSessionOfEvent key={session.data.updated_at} session={session.data} onReload={session.reload} />
}

function EditSessionOfEvent({ session, onReload }) {
  const navigate = useNavigate()
  const event = useAdminRead(signal => getAdminEvent(session.event_id, { signal }))
  if (event.status === 'loading') return <AdminLoading what="the event" />
  if (event.status === 'not-found') return NOT_FOUND
  if (event.status !== 'ready') return <AdminLoadFailed what="The event" onRetry={event.reload} />
  const live = event.data
  const back = `/admin/academy/events/${live.id}`
  if (!sessionEditable(session, live)) {
    return <ReadOnly title={live.title} back={back} line="A cancelled session, or a session of a cancelled or completed event, is read-only." />
  }
  return (
    <section className="ws-section ws-admin" aria-labelledby="page-title">
      <AdminHead label={live.title}>{session.title || 'Edit a session'}</AdminHead>
      <SessionForm event={live} session={session} onReload={onReload} onSaved={() => navigate(back, { replace: true, state: { session: 'updated' } })} />
    </section>
  )
}

function ReadOnly({ title, back, line }) {
  return (
    <section className="ws-section ws-admin" aria-labelledby="page-title">
      <AdminHead label={title}>This can’t be changed</AdminHead>
      <p className="ws-auth-line">{line}</p>
      <div className="ws-auth-aside"><TextLink to={back}>Back to the event</TextLink></div>
    </section>
  )
}

export function SessionForm({ event, session = null, onSaved, onReload }) {
  const id = useId()
  const creating = !session
  const zone = entryZone(session, event)
  const zoneKnown = entryZoneKnown(session, event)
  const timesFixed = !timesEditable(session) || !zoneKnown
  const { onAccessLost } = useOutletContext() ?? { onAccessLost: () => false }
  const [form, setForm] = useState(() => (creating ? emptySessionForm(event) : sessionFormFromSession(session, event)))
  const [errors, setErrors] = useState({})
  const [failure, setFailure] = useState(null)
  const [unchanged, setUnchanged] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const [pending, setPending] = useState(false)
  const summary = useRef(null)
  const modes = sessionModes(event)

  useEffect(() => { if (failure) summary.current?.focus() }, [failure, attempt])

  const update = values => {
    setUnchanged(false)
    setForm(current => ({ ...current, ...values }))
  }
  const set = name => change => update({ [name]: change.target.value })

  const fail = (kind, fieldErrors = {}) => {
    setErrors(fieldErrors)
    setFailure({ kind, message: SAVE_MESSAGES[kind] })
    setAttempt(value => value + 1)
  }

  const onSubmit = async submitted => {
    submitted.preventDefault()
    if (pending) return
    setUnchanged(false)
    const found = validateSessionForm(form, { event, zone, timesFixed })
    if (Object.keys(found).length) return fail('fields', found)
    const body = creating ? sessionCreateBody(form, zone) : sessionUpdateBody(session, event, form)
    if (!creating && Object.keys(body).length === 0) {
      setErrors({})
      setFailure(null)
      return setUnchanged(true)
    }
    setPending(true)
    setFailure(null)
    setErrors({})
    try {
      await (creating ? createEventSession(event.id, body) : updateEventSession(session.id, body))
    } catch (error) {
      setPending(false)
      const kind = adminFailure(error)
      if (onAccessLost(kind)) return
      return fail(kind, kind === 'fields' ? error.fields : {})
    }
    onSaved()
  }

  const field = name => ({ id: `${id}-${name}`, name, error: errors[name] })
  const venue = needsVenue(form.delivery_mode)
  return (
    <form className="ws-form ws-admin-form" onSubmit={onSubmit} noValidate>
      <FormMessage failure={failure} messageRef={summary} />
      {failure && ['session-not-editable', 'not-editable', 'unreachable'].includes(failure.kind) && onReload && (
        <button type="button" className="ws-text-link" onClick={onReload}><span>Reload the session</span></button>
      )}
      {unchanged && <p className="ws-auth-status" role="status">Nothing has changed, so nothing was saved.</p>}
      {!zoneKnown && (
        <p className="ws-auth-status" role="status">
          This session’s timezone, {zone}, isn’t one this browser knows, so its times can’t be shown or changed here: they are kept exactly as stored, and nothing is guessed. Its other details can still be edited.
        </p>
      )}
      {zoneKnown && session?.timezone && (
        <p className="ws-auth-status">This session has its own timezone, {session.timezone}: its times are entered in it.</p>
      )}
      <Field {...field('title')} label="Title" value={form.title} onChange={set('title')} maxLength={200} hint="Optional. Without one, the session is numbered." />
      <TimeField
        id={`${id}-starts`} name="starts_at" label="Starts" zone={zone} value={form.starts} choice={form.startsChoice}
        disabled={timesFixed} error={errors.starts_at} unavailable={!zoneKnown} stored={session?.starts_at}
        hint={timesFixed && zoneKnown ? `A ${session.status} session can’t be rescheduled.` : undefined}
        onChange={value => update({ starts: value, startsChoice: '' })} onChoice={iso => update({ startsChoice: iso })}
      />
      <TimeField
        id={`${id}-ends`} name="ends_at" label="Ends" zone={zone} value={form.ends} choice={form.endsChoice}
        disabled={timesFixed} error={errors.ends_at} unavailable={!zoneKnown} stored={session?.ends_at}
        onChange={value => update({ ends: value, endsChoice: '' })} onChoice={iso => update({ endsChoice: iso })}
      />
      <SelectField
        {...field('delivery_mode')} label="Delivery" value={form.delivery_mode} onChange={set('delivery_mode')} options={modes}
        placeholder={modes.length > 1 ? 'Choose how it is delivered' : undefined} disabled={modes.length === 1} required
        hint={modes.length === 1 ? 'A session has its event’s delivery; only a hybrid event mixes them.' : undefined}
      />
      {(venue || form.venue_name || form.venue_address) && (
        <>
          <Field {...field('venue_name')} label="Venue name" value={form.venue_name} onChange={set('venue_name')} maxLength={200} required={venue} hint={venue ? 'Required for an in-person or hybrid session.' : undefined} />
          <TextAreaField {...field('venue_address')} label="Venue address" value={form.venue_address} onChange={set('venue_address')} maxLength={500} rows={3} required={venue} />
        </>
      )}
      <Field {...field('join_url')} label="Join link" value={form.join_url} onChange={set('join_url')} type="url" maxLength={2048} hint="Optional. Never shown on the public event page." />
      <TextAreaField {...field('join_instructions')} label="Join instructions" value={form.join_instructions} onChange={set('join_instructions')} maxLength={20000} rows={4} hint="Optional." />
      <TextAreaField {...field('description')} label="Description" value={form.description} onChange={set('description')} maxLength={20000} rows={4} hint="Optional." />
      <Field {...field('sequence')} label="Sequence" value={form.sequence} onChange={set('sequence')} inputMode="numeric" hint="Optional. Orders sessions that start at the same time." />
      <div className="ws-admin-actions">
        <button type="submit" className="ws-button" disabled={pending} aria-busy={pending}>
          {pending ? 'Saving' : creating ? 'Add session' : 'Save changes'}
        </button>
        <TextLink to={`/admin/academy/events/${event.id}`} arrow={false}>Cancel</TextLink>
      </div>
    </form>
  )
}
