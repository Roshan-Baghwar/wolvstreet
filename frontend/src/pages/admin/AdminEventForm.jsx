import { useEffect, useId, useMemo, useRef, useState } from 'react'
import { useNavigate, useOutletContext, useParams } from 'react-router-dom'
import { createAdminEvent, getAdminEvent, updateAdminEvent } from '../../api/academyAdmin'
import { TextLink } from '../../components/actions/Actions'
import {
  adminFailure, coverageAllowed, createBody, DELIVERY_MODES, emptyForm, EVENT_TYPES, fixedFields, formFromEvent, isEditable, isEventId,
  SAVE_MESSAGES, timezoneOptions, updateBody, validateForm, windowLocked,
} from '../../components/admin/adminEvents'
import TimeField from '../../components/admin/TimeField'
import { isZone } from '../../components/admin/eventTime'
import { Consent, Field, FormMessage, SelectField, TextAreaField } from '../../components/forms/Form'
import { useAdminRead } from '../../hooks/useAdminRead'
import { useDocumentTitle } from '../../hooks/useDocumentTitle'
import { AdminHead, AdminLoadFailed, AdminLoading, AdminNotFound } from './AdminParts'

// /admin/academy/events/new and /admin/academy/events/:eventId/edit: the B-1
// event form. Create makes a draft; edit sends only the changed fields. The
// registration window (B-2a) is wall-clock time in the event's zone, sent
// only when its field changed. Every save is one explicit request: never
// retried.

export function AdminEventCreate() {
  useDocumentTitle('New Academy event')
  const navigate = useNavigate()
  return (
    <section className="ws-section ws-admin" aria-labelledby="page-title">
      <AdminHead>New event</AdminHead>
      <p className="ws-auth-line">The event is created as a draft. Drafts are not public.</p>
      <EventForm onSaved={saved => navigate(`/admin/academy/events/${saved.id}`, { replace: true, state: { saved: 'created' } })} />
    </section>
  )
}

export function AdminEventEdit() {
  const { eventId } = useParams()
  if (!isEventId(eventId)) return <AdminNotFound line="This event does not exist." />
  return <EditEvent key={eventId} eventId={eventId} />
}

function EditEvent({ eventId }) {
  useDocumentTitle('Edit Academy event')
  const navigate = useNavigate()
  const event = useAdminRead(signal => getAdminEvent(eventId, { signal }))
  if (event.status === 'loading') return <AdminLoading what="the event" />
  if (event.status === 'not-found') return <AdminNotFound line="This event does not exist." />
  if (event.status !== 'ready') return <AdminLoadFailed what="The event" onRetry={event.reload} />
  const live = event.data
  const back = `/admin/academy/events/${live.id}`
  if (!isEditable(live)) {
    return (
      <section className="ws-section ws-admin" aria-labelledby="page-title">
        <AdminHead label={live.title}>This event can no longer be edited</AdminHead>
        <p className="ws-auth-line">Cancelled and completed events are read-only.</p>
        <div className="ws-auth-aside"><TextLink to={back}>Back to the event</TextLink></div>
      </section>
    )
  }
  return (
    <section className="ws-section ws-admin" aria-labelledby="page-title">
      <AdminHead label="Edit event">{live.title}</AdminHead>
      <EventForm
        key={live.updated_at}
        event={live}
        onReload={event.reload}
        onSaved={() => navigate(back, { replace: true, state: { saved: 'updated' } })}
      />
    </section>
  )
}

export function EventForm({ event = null, onSaved, onReload, supportedZones }) {
  const id = useId()
  const creating = !event
  const fixed = fixedFields(event)
  const { onAccessLost } = useOutletContext() ?? { onAccessLost: () => false }
  const [form, setForm] = useState(() => (creating ? emptyForm() : formFromEvent(event)))
  const [errors, setErrors] = useState({})
  const [failure, setFailure] = useState(null) // { kind, message }
  const [unchanged, setUnchanged] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const [pending, setPending] = useState(false)
  const summary = useRef(null)
  const zones = useMemo(
    () => timezoneOptions({ stored: event?.timezone, ...(supportedZones ? { supported: supportedZones } : {}) }),
    [event, supportedZones],
  )

  useEffect(() => { if (failure) summary.current?.focus() }, [failure, attempt])

  const update = values => {
    setUnchanged(false)
    setForm(current => ({ ...current, ...values }))
  }
  const set = name => change => {
    const { type, checked, value } = change.target
    update({ [name]: type === 'checkbox' ? checked : value })
  }
  const lockWindow = windowLocked(event, form)
  const storedZoneUnknown = Boolean(event) && !isZone(event.timezone)

  const fail = (kind, fieldErrors = {}) => {
    setErrors(fieldErrors)
    setFailure({ kind, message: SAVE_MESSAGES[kind] })
    setAttempt(value => value + 1)
  }

  const onSubmit = async submitted => {
    submitted.preventDefault()
    if (pending) return
    setUnchanged(false)
    const found = validateForm(form, { fixed, lockWindow })
    if (Object.keys(found).length) return fail('fields', found)
    const changes = creating ? createBody(form) : updateBody(event, form)
    if (!creating && Object.keys(changes).length === 0) {
      setErrors({})
      setFailure(null)
      return setUnchanged(true)
    }
    setPending(true)
    setFailure(null)
    setErrors({})
    let saved
    try {
      saved = creating ? await createAdminEvent(changes) : await updateAdminEvent(event.id, changes)
    } catch (error) {
      setPending(false)
      const kind = adminFailure(error)
      if (onAccessLost(kind)) return
      if (kind === 'duplicate-slug') return fail(kind, { slug: 'Another event already uses this slug.' })
      return fail(kind, kind === 'fields' ? error.fields : {})
    }
    onSaved(saved)
  }

  const allowed = coverageAllowed(form)
  const losingCoverage = Boolean(event?.participation_policy) && form.delivery_mode !== 'online'
  const field = name => ({ id: `${id}-${name}`, name, error: errors[name] })

  return (
    <form className="ws-form ws-admin-form" onSubmit={onSubmit} noValidate>
      <FormMessage failure={failure} messageRef={summary} />
      {['not-editable', 'unreachable'].includes(failure?.kind) && onReload && (
        <button type="button" className="ws-text-link" onClick={onReload}><span>Reload event</span></button>
      )}
      {unchanged && <p className="ws-auth-status" role="status">Nothing has changed, so nothing was saved.</p>}
      <Field {...field('title')} label="Title" value={form.title} onChange={set('title')} maxLength={200} required />
      <Field
        {...field('slug')} label="Slug" value={form.slug} onChange={set('slug')} maxLength={200} required
        disabled={fixed.includes('slug')} autoCapitalize="none" spellCheck={false}
        hint={fixed.includes('slug') ? 'A published event keeps its slug.' : 'The event’s public address: lowercase letters and digits, with hyphens between words. For example, market-structure-workshop.'}
      />
      <TextAreaField {...field('summary')} label="Summary" value={form.summary} onChange={set('summary')} maxLength={500} rows={3} hint="Optional. Up to 500 characters." />
      <TextAreaField {...field('description')} label="Description" value={form.description} onChange={set('description')} maxLength={20000} rows={8} hint="Optional. Separate paragraphs with a blank line." />
      <SelectField {...field('event_type')} label="Event type" value={form.event_type} onChange={set('event_type')} options={EVENT_TYPES} placeholder="Choose a type" required />
      <SelectField {...field('delivery_mode')} label="Delivery" value={form.delivery_mode} onChange={set('delivery_mode')} options={DELIVERY_MODES} placeholder="Choose how it is delivered" required />
      <SelectField
        {...field('timezone')} label="Timezone" value={form.timezone} onChange={set('timezone')} options={zones.map(zone => [zone, zone])}
        disabled={fixed.includes('timezone')} required
        hint={fixed.includes('timezone') ? 'A published event keeps its timezone.' : 'The event’s dates and times are stated in this timezone.'}
      />
      {event && form.timezone !== event.timezone && (
        <p className="ws-auth-status" role="status">
          Stored times, the sessions’ and the registration window’s, are fixed moments: changing the timezone changes how they read, not when they happen.
        </p>
      )}
      <Field {...field('capacity')} label="Capacity" value={form.capacity} onChange={set('capacity')} inputMode="numeric" hint="The number of confirmed places. Leave empty for unlimited." />
      <Consent id={`${id}-waitlist`} name="waitlist_enabled" checked={form.waitlist_enabled} onChange={set('waitlist_enabled')}>
        Offer a waitlist when the event is full
      </Consent>
      <fieldset className="ws-consents" aria-describedby={`${id}-window-note`}>
        <legend>Registration window</legend>
        <p className="ws-field-hint" id={`${id}-window-note`}>
          Optional. Left empty, registration opens when the event is published and closes when its first session starts.
          {storedZoneUnknown && ` This event’s timezone, ${event.timezone}, isn’t one this browser knows, so the window can’t be shown or changed here: it is kept exactly as stored.`}
          {lockWindow && !storedZoneUnknown && ' Save the timezone change first: the window is then entered in the new timezone.'}
        </p>
        <TimeField
          id={`${id}-opens`} name="registration_opens_at" label="Registration opens" zone={lockWindow ? event.timezone : form.timezone}
          value={form.opens} choice={form.opensChoice} disabled={lockWindow} error={errors.registration_opens_at}
          unavailable={storedZoneUnknown} stored={event?.registration_opens_at}
          onChange={value => update({ opens: value, opensChoice: '' })} onChoice={iso => update({ opensChoice: iso })}
        />
        <TimeField
          id={`${id}-closes`} name="registration_closes_at" label="Registration closes" zone={lockWindow ? event.timezone : form.timezone}
          value={form.closes} choice={form.closesChoice} disabled={lockWindow} error={errors.registration_closes_at}
          unavailable={storedZoneUnknown} stored={event?.registration_closes_at}
          onChange={value => update({ closes: value, closesChoice: '' })} onChoice={iso => update({ closesChoice: iso })}
        />
      </fieldset>
      <fieldset className="ws-consents" aria-describedby={`${id}-coverage-note`}>
        <legend>Participation policy</legend>
        <Consent id={`${id}-covered`} name="participation_policy" checked={form.covered && allowed} disabled={!allowed} onChange={set('covered')} error={errors.participation_policy}>
          Covered by the Academy participation policy
        </Consent>
        {errors.participation_policy && <p className="ws-field-error">{errors.participation_policy}</p>}
        <p className="ws-field-hint" id={`${id}-coverage-note`}>
          Coverage is available for online events only. Coverage alone does not open registration: that also needs a published policy version and a published event whose registration window is open. Each participant acknowledges the policy themselves when they register.
        </p>
        {losingCoverage && <p className="ws-auth-status" role="status">This event will no longer be covered when you save, because it will not be online.</p>}
      </fieldset>
      <div className="ws-admin-actions">
        <button type="submit" className="ws-button" disabled={pending} aria-busy={pending}>
          {pending ? 'Saving' : creating ? 'Create draft event' : 'Save changes'}
        </button>
        <TextLink to={creating ? '/admin/academy/events' : `/admin/academy/events/${event.id}`} arrow={false}>Cancel</TextLink>
      </div>
    </form>
  )
}
