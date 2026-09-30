import { parseInstant } from '../../api/academy.js'

// How a public Academy event is stated on the homepage. Dates and times are
// given in the event's own timezone, and the zone is always named.

const EVENT_TYPES = {
  open_session: 'Open session',
  workshop: 'Workshop',
  weekend_bootcamp: 'Weekend bootcamp',
  intensive_bootcamp: 'Intensive bootcamp',
  other_programme: 'Academy event',
}

const DELIVERY = { online: 'Online', physical: 'In person', hybrid: 'Online and in person' }

export const eventTypeLabel = type => EVENT_TYPES[type] || 'Academy event'
export const deliveryLabel = mode => DELIVERY[mode] || ''

export function zoneOf(timezone) {
  try {
    new Intl.DateTimeFormat('en-GB', { timeZone: timezone })
    return timezone
  } catch {
    return 'UTC'
  }
}

export function parts(date, timeZone) {
  const values = {}
  const format = new Intl.DateTimeFormat('en-GB', {
    timeZone, weekday: 'short', day: 'numeric', month: 'short', year: 'numeric',
    hour: '2-digit', minute: '2-digit', hourCycle: 'h23', timeZoneName: 'short',
  })
  for (const { type, value } of format.formatToParts(date)) values[type] = value
  return values
}

// { weekday, day, month, date, time, iso } for a list row, or null without a schedule.
export function eventWhen(event) {
  const start = parseInstant(event?.starts_at)
  if (!start) return null
  const zone = zoneOf(event.timezone)
  const end = parseInstant(event.ends_at)
  const s = parts(start, zone)
  const e = end ? parts(end, zone) : null
  const sameDay = !e || (s.day === e.day && s.month === e.month && s.year === e.year)

  let date = `${s.weekday} ${s.day} ${s.month} ${s.year}`
  if (!sameDay) {
    date = s.year !== e.year ? `${s.day} ${s.month} ${s.year} – ${e.day} ${e.month} ${e.year}`
      : s.month !== e.month ? `${s.day} ${s.month} – ${e.day} ${e.month} ${e.year}`
        : `${s.day}–${e.day} ${s.month} ${s.year}`
  }
  const time = sameDay && e ? `${s.hour}:${s.minute}–${e.hour}:${e.minute} ${s.timeZoneName}`
    : `${sameDay ? '' : 'Starts '}${s.hour}:${s.minute} ${s.timeZoneName}`
  return { weekday: s.weekday, day: s.day, month: s.month, date, time, iso: start.toISOString() }
}

// Registration state in plain words; never a countdown or a seat count.
export function availabilityLabel(event, { now = new Date() } = {}) {
  if (!event?.registration_open) {
    const opens = parseInstant(event?.registration_opens_at)
    if (opens && opens > now) {
      const s = parts(opens, zoneOf(event.timezone))
      return `Registration opens ${s.day} ${s.month}`
    }
    return 'Registration closed'
  }
  if (event.capacity_state === 'waitlist') return 'Full — waitlist open'
  if (event.capacity_state === 'full') return 'Full'
  return 'Places available'
}
