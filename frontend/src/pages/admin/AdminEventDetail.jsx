import { useCallback, useEffect, useRef, useState } from 'react'
import { useLocation, useParams } from 'react-router-dom'
import { getAdminEvent, listEventRegistrations, listEventSessions } from '../../api/academyAdmin'
import { ButtonLink, TextLink } from '../../components/actions/Actions'
import { instantLabel, paragraphs } from '../../components/academy/eventDetail'
import {
  capacityName, coverageName, createdName, deliveryName, eventTypeName, isEditable, isEventId, statusName, windowCloses, windowOpens,
} from '../../components/admin/adminEvents'
import { LIFECYCLE_DONE } from '../../components/admin/adminLifecycle'
import { SESSION_DONE } from '../../components/admin/adminSessions'
import { Facts } from '../../components/page/PageIntro'
import { useAdminRead } from '../../hooks/useAdminRead'
import { useDocumentTitle } from '../../hooks/useDocumentTitle'
import { AdminHead, AdminLoadFailed, AdminLoading, AdminNotFound } from './AdminParts'
import EventLifecycle from './AdminLifecycle'
import EventRoster from './AdminRoster'
import EventSessions from './AdminSessions'

const SAVED = { created: 'Event created as a draft.', updated: 'Changes saved.' }

// What a page arriving from a form says: { text, focus: 'event' | 'sessions' }.
function arrivalNotice(state) {
  if (SAVED[state?.saved]) return { text: SAVED[state.saved], focus: 'event' }
  if (SESSION_DONE[state?.session]) return { text: SESSION_DONE[state.session], focus: 'sessions' }
  return null
}

// /admin/academy/events/:eventId: every field of the admin event, read-only;
// Edit while it is a draft or published; its lifecycle actions (B-2b) and its
// sessions (B-2a); its read-only registration roster (B-3). The event, its
// sessions and its registrations are read once each (the sessions shared by
// the actions and the list), and all are read again after every action.
export default function AdminEventDetail() {
  const { eventId } = useParams()
  if (!isEventId(eventId)) return <AdminNotFound line="This event does not exist." />
  return <EventDetail key={eventId} eventId={eventId} />
}

function EventDetail({ eventId }) {
  const { state } = useLocation()
  const [round, setRound] = useState(0)
  const [notice, setNotice] = useState(() => arrivalNotice(state))
  const refresh = useCallback(next => { setNotice(next ?? null); setRound(value => value + 1) }, [])
  return <EventPage key={round} eventId={eventId} notice={notice} refresh={refresh} />
}

function EventPage({ eventId, notice, refresh }) {
  const event = useAdminRead(signal => getAdminEvent(eventId, { signal }))
  const sessions = useAdminRead(signal => listEventSessions(eventId, { signal }))
  const registrations = useAdminRead(signal => listEventRegistrations(eventId, { signal }))
  useDocumentTitle(event.data ? event.data.title : 'Academy event')
  if (event.status === 'loading') return <AdminLoading what="the event" />
  if (event.status === 'not-found') return <AdminNotFound line="This event does not exist." />
  if (event.status !== 'ready') return <AdminLoadFailed what="The event" onRetry={event.reload} />
  const live = event.data
  return (
    <EventFacts
      event={live}
      notice={notice}
      actions={<EventLifecycle event={live} sessions={sessions} onDone={kind => refresh({ text: LIFECYCLE_DONE[kind], focus: 'event' })} onReload={() => refresh()} />}
    >
      <EventSessions event={live} sessions={sessions} notice={notice} onDone={kind => refresh({ text: SESSION_DONE[kind], focus: 'sessions' })} onReload={() => refresh()} />
      <EventRoster event={live} registrations={registrations} />
    </EventFacts>
  )
}

export function EventFacts({ event, notice = null, actions = null, children }) {
  const saved = notice?.focus === 'event' ? notice.text : null
  const heading = useRef(null)
  useEffect(() => { if (saved) heading.current?.focus() }, [saved])
  const items = [
    ['Status', statusName(event.status)],
    ['Slug', event.slug],
    ['Type', eventTypeName(event.event_type)],
    ['Delivery', deliveryName(event.delivery_mode)],
    ['Timezone', event.timezone],
    ['Capacity', capacityName(event)],
    ['Waitlist', event.waitlist_enabled ? 'Offered when full' : 'Not offered'],
    ['Coverage', coverageName(event)],
    ['Registration opens', windowOpens(event)],
    ['Registration closes', windowCloses(event)],
    event.published_at && ['Published', instantLabel(event.published_at, event.timezone)],
    event.cancelled_at && ['Cancelled', instantLabel(event.cancelled_at, event.timezone)],
    event.cancellation_reason && ['Cancellation reason', event.cancellation_reason],
    event.completed_at && ['Completed', instantLabel(event.completed_at, event.timezone)],
    ['Created', createdName(event)],
    ['Last updated', instantLabel(event.updated_at, event.timezone)],
  ].filter(Boolean)
  return (
    <section className="ws-section ws-admin" aria-labelledby="page-title">
      <AdminHead
        label={`Academy event · ${statusName(event.status)}`}
        headingRef={heading}
        aside={isEditable(event) && <ButtonLink to={`/admin/academy/events/${event.id}/edit`}>Edit event</ButtonLink>}
      >
        {event.title}
      </AdminHead>
      {saved && <p className="ws-auth-status" role="status">{saved}</p>}
      <Facts items={items} />
      {actions}
      {event.summary && (
        <div className="ws-admin-text">
          <h2>Summary</h2>
          <p>{event.summary}</p>
        </div>
      )}
      {event.description && (
        <div className="ws-admin-text">
          <h2>Description</h2>
          {paragraphs(event.description).map((text, index) => <p key={index}>{text}</p>)}
        </div>
      )}
      {children}
      <div className="ws-auth-aside">
        {event.status !== 'draft' && <TextLink to={`/academy/events/${event.slug}`}>View the public page</TextLink>}
        <TextLink to="/admin/academy/events">All events</TextLink>
      </div>
    </section>
  )
}
