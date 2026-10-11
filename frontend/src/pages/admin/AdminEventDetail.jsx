import { useEffect, useRef } from 'react'
import { useLocation, useParams } from 'react-router-dom'
import { getAdminEvent } from '../../api/academyAdmin'
import { ButtonLink, TextLink } from '../../components/actions/Actions'
import { instantLabel, paragraphs } from '../../components/academy/eventDetail'
import {
  capacityName, coverageName, createdName, deliveryName, eventTypeName, isEditable, isEventId, statusName, windowCloses, windowOpens,
} from '../../components/admin/adminEvents'
import { Facts } from '../../components/page/PageIntro'
import { useAdminRead } from '../../hooks/useAdminRead'
import { useDocumentTitle } from '../../hooks/useDocumentTitle'
import { AdminHead, AdminLoadFailed, AdminLoading, AdminNotFound } from './AdminParts'
import EventSessions from './AdminSessions'

const SAVED = { created: 'Event created as a draft.', updated: 'Changes saved.' }

// /admin/academy/events/:eventId: every field of the admin event, read-only.
// Edit only while the event is a draft or published, and its sessions
// (B-2a). Event lifecycle actions (B-2b) and the roster (B-3) come later.
export default function AdminEventDetail() {
  const { eventId } = useParams()
  if (!isEventId(eventId)) return <AdminNotFound line="This event does not exist." />
  return <EventDetail key={eventId} eventId={eventId} />
}

function EventDetail({ eventId }) {
  const event = useAdminRead(signal => getAdminEvent(eventId, { signal }))
  useDocumentTitle(event.data ? event.data.title : 'Academy event')
  if (event.status === 'loading') return <AdminLoading what="the event" />
  if (event.status === 'not-found') return <AdminNotFound line="This event does not exist." />
  if (event.status !== 'ready') return <AdminLoadFailed what="The event" onRetry={event.reload} />
  return <EventFacts event={event.data}><EventSessions event={event.data} /></EventFacts>
}

export function EventFacts({ event, children }) {
  const { state } = useLocation()
  const saved = SAVED[state?.saved]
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
      <div className="ws-auth-aside"><TextLink to="/admin/academy/events">All events</TextLink></div>
    </section>
  )
}
