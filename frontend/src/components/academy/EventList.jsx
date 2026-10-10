import { Link } from 'react-router-dom'
import { EVENTS as COPY } from '../../content/academy'
import { availabilityLabel, deliveryLabel, eventTypeLabel, eventWhen } from '../home/eventFormat'
import '../home/AcademyOpenDoor.css'
import './EventList.css'

// The Academy calendar: the homepage's programme listing, with each row a
// link to its event. Loading, empty and error are stated, never faked.
// `now` exists for tests, like EventPage's.
export default function EventList({ status, events = [], retry, labelledBy, now }) {
  return (
    <div className="ws-events" aria-live="polite" aria-busy={status === 'loading'}>
      {status === 'loading' && <p className="ws-events-message ws-info">{COPY.loading}</p>}
      {status === 'error' && (
        <div className="ws-events-message">
          <p>{COPY.error}</p>
          {retry && <button type="button" className="ws-text-link" onClick={retry}><span>{COPY.retry}</span></button>}
        </div>
      )}
      {status === 'ready' && events.length === 0 && <p className="ws-events-message">{COPY.empty}</p>}
      {status === 'ready' && events.length > 0 && (
        <ol className="ws-events-list" aria-labelledby={labelledBy}>
          {events.map(event => <EventRow key={event.id} event={event} now={now} />)}
        </ol>
      )}
    </div>
  )
}

// Shared with the homepage listing, where the row sits under an h3 and so
// takes an h4.
export function EventRow({ event, heading: Heading = 'h3', now }) {
  const when = eventWhen(event)
  const kind = [eventTypeLabel(event.event_type), deliveryLabel(event.delivery_mode)].filter(Boolean).join(' · ')
  return (
    <li className="ws-event ws-event-linked">
      <p className="ws-event-day" aria-hidden="true">
        <span className="ws-event-num">{when.day}</span>
        <span className="ws-info">{when.month} · {when.weekday}</span>
      </p>
      <div className="ws-event-main">
        <p className="ws-info">{kind}</p>
        <Heading className="ws-event-title"><Link to={`/academy/events/${encodeURIComponent(event.slug)}`}>{event.title}</Link></Heading>
        {event.summary && <p className="ws-event-summary">{event.summary}</p>}
      </div>
      <dl className="ws-event-when">
        <div><dt className="ws-visually-hidden">Date</dt><dd><time dateTime={when.iso}>{when.date}</time></dd></div>
        <div><dt className="ws-visually-hidden">Time</dt><dd>{when.time}</dd></div>
        <div><dt className="ws-visually-hidden">Registration</dt><dd className="ws-info">{availabilityLabel(event, { now })}</dd></div>
      </dl>
    </li>
  )
}
