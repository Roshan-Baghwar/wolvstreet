import { Link, useSearchParams } from 'react-router-dom'
import { EVENT_STATUSES, listAdminEvents } from '../../api/academyAdmin'
import { ButtonLink } from '../../components/actions/Actions'
import { createdName, deliveryName, eventTypeName, statusName } from '../../components/admin/adminEvents'
import { useAdminRead } from '../../hooks/useAdminRead'
import { useDocumentTitle } from '../../hooks/useDocumentTitle'
import { AdminHead, AdminLoadFailed, AdminLoading } from './AdminParts'

const FILTERS = [['', 'All'], ...EVENT_STATUSES.map(status => [status, statusName(status)])]

// /admin/academy/events: every Academy event, newest first, drafts included,
// narrowed by ?status=. Only what the list endpoint returns is shown; session
// dates and counts would take one more request per event (later slices).
export default function AdminEvents() {
  useDocumentTitle('Academy events')
  const [params] = useSearchParams()
  const requested = params.get('status')
  const status = EVENT_STATUSES.includes(requested) ? requested : ''
  return <EventList key={status} status={status} />
}

function EventList({ status }) {
  const events = useAdminRead(signal => listAdminEvents({ status, signal }))
  if (events.status === 'loading') return <AdminLoading what="events" />
  if (events.status !== 'ready') return <AdminLoadFailed what="The events" onRetry={events.reload} />
  const filter = status ? statusName(status).toLowerCase() : ''
  return (
    <section className="ws-section ws-admin" aria-labelledby="page-title">
      <AdminHead aside={<ButtonLink to="/admin/academy/events/new">New event</ButtonLink>}>Events</AdminHead>
      <nav className="ws-admin-filter" aria-label="Filter events by status">
        {FILTERS.map(([value, label]) => (
          <Link key={label} to={value ? `?status=${value}` : '.'} aria-current={value === status ? 'page' : undefined}>{label}</Link>
        ))}
      </nav>
      {events.data.length === 0
        ? <p className="ws-auth-line">{filter ? `No ${filter} events.` : 'No events yet. Create one to start.'}</p>
        : <EventTable events={events.data} filter={filter} />}
    </section>
  )
}

function EventTable({ events, filter }) {
  return (
    <div className="ws-admin-table-wrap" role="region" aria-labelledby="events-caption" tabIndex={0}>
      <table className="ws-admin-table">
        <caption id="events-caption" className="ws-visually-hidden">{filter ? `${statusName(filter)} Academy events` : 'Academy events'}, newest first</caption>
        <thead>
          <tr>
            <th scope="col">Event</th>
            <th scope="col">Status</th>
            <th scope="col">Type</th>
            <th scope="col">Delivery</th>
            <th scope="col">Coverage</th>
            <th scope="col">Created</th>
          </tr>
        </thead>
        <tbody>
          {events.map(event => (
            <tr key={event.id}>
              <th scope="row">
                <Link to={`/admin/academy/events/${event.id}`}>{event.title}</Link>
                <span className="ws-admin-slug">{event.slug}</span>
              </th>
              <td>{statusName(event.status)}</td>
              <td>{eventTypeName(event.event_type)}</td>
              <td>{deliveryName(event.delivery_mode)}</td>
              <td>{event.participation_policy ? 'Covered' : 'Not covered'}</td>
              <td>{createdName(event)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
