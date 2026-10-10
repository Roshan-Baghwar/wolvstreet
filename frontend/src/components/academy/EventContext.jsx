import { usePublicEvent } from '../../hooks/usePublicEvent'
import { deliveryLabel, eventWhen, zoneOf } from '../home/eventFormat'

// The context strip (UX §13.1, §17.2): what the person is registering for,
// kept visible through sign-in, account creation and confirmation. Dates and
// times are the event's own: the time carries its offset and the zone is
// named. `onCancel`, when given, is the visible way to stop.
export function EventContext({ event, slug, onCancel }) {
  const when = event ? eventWhen(event) : null
  const details = event ? [
    when && `${when.date} · ${when.time}`,
    zoneOf(event.timezone).replace(/_/g, ' '),
    deliveryLabel(event.delivery_mode),
  ].filter(Boolean) : []
  return (
    <aside className="ws-intent" aria-label="What you are doing">
      <p className="ws-info">Academy event registration</p>
      <p className="ws-intent-title">{event?.title ?? slug}</p>
      {details.length > 0 && <p className="ws-intent-details">{details.join(' · ')}</p>}
      {onCancel && <button type="button" className="ws-text-link" onClick={onCancel}><span>Cancel</span></button>}
    </aside>
  )
}

// The strip for an event known only by its slug: the slug until the public
// event has loaded, and still the slug if it cannot be.
export function EventContextBySlug({ slug, onCancel }) {
  const { status, event } = usePublicEvent(slug)
  return <EventContext event={status === 'ready' ? event : null} slug={slug} onCancel={onCancel} />
}
