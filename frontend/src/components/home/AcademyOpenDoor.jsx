import { TextLink } from '../actions/Actions'
import { Facts } from '../page/PageIntro'
import { ACADEMY_DOOR as COPY } from '../../content/home'
import { useUpcomingEvents } from '../../hooks/useUpcomingEvents'
import { availabilityLabel, deliveryLabel, eventTypeLabel, eventWhen } from './eventFormat'
import './AcademyOpenDoor.css'

// Academy as the low-commitment way in, with real upcoming events from the
// public Academy API. The static half renders at once; the listing is an
// island that settles into events, a calm empty state or an error.
export default function AcademyOpenDoor() {
  const state = useUpcomingEvents(3)
  return (
    <section id="academy-events" className="ws-section ws-home-section ws-split" aria-labelledby="academy-door-title">
      <div className="ws-split-head" data-reveal>
        <p className="ws-info">{COPY.label}</p>
        <h2 id="academy-door-title">{COPY.title}</h2>
        <p className="ws-home-lead">{COPY.lead}</p>
        <Facts items={COPY.facts} />
        <TextLink to={COPY.link.to}>{COPY.link.label}</TextLink>
      </div>
      <div className="ws-split-body" data-reveal style={{ '--d': '90ms' }}>
        <h3 className="ws-events-title" id="academy-events-title">{COPY.listTitle}</h3>
        <EventListing {...state} />
      </div>
    </section>
  )
}

export function EventListing({ status, events = [], retry }) {
  return (
    <div className="ws-events" aria-live="polite" aria-busy={status === 'loading'}>
      {status === 'loading' && <p className="ws-events-message ws-info">{COPY.loading}</p>}
      {status === 'error' && (
        <div className="ws-events-message">
          <p>{COPY.error}</p>
          {retry && <button type="button" className="ws-text-link" onClick={retry}><span>{COPY.retry}</span></button>}
        </div>
      )}
      {status === 'ready' && events.length === 0 && (
        <div className="ws-events-message">
          <p>{COPY.empty}</p>
          <TextLink to={COPY.link.to}>{COPY.link.label}</TextLink>
        </div>
      )}
      {status === 'ready' && events.length > 0 && (
        <ol className="ws-events-list" aria-labelledby="academy-events-title">
          {events.map(event => <EventRow key={event.id} event={event} />)}
        </ol>
      )}
    </div>
  )
}

function EventRow({ event }) {
  const when = eventWhen(event)
  const kind = [eventTypeLabel(event.event_type), deliveryLabel(event.delivery_mode)].filter(Boolean).join(' · ')
  return (
    <li className="ws-event">
      <p className="ws-event-day" aria-hidden="true">
        <span className="ws-event-num">{when.day}</span>
        <span className="ws-info">{when.month} · {when.weekday}</span>
      </p>
      <div className="ws-event-main">
        <p className="ws-info">{kind}</p>
        <h4>{event.title}</h4>
        {event.summary && <p className="ws-event-summary">{event.summary}</p>}
      </div>
      <dl className="ws-event-when">
        <div><dt className="ws-visually-hidden">Date</dt><dd><time dateTime={when.iso}>{when.date}</time></dd></div>
        <div><dt className="ws-visually-hidden">Time</dt><dd>{when.time}</dd></div>
        <div><dt className="ws-visually-hidden">Registration</dt><dd className="ws-info">{availabilityLabel(event)}</dd></div>
      </dl>
    </li>
  )
}
