import { eventTime } from './adminLifecycle.js'

// The read-only registration roster of an Academy event (Milestone B-3,
// Issue #106), from the one admin read GET …/events/{id}/registrations
// (AdminRegistration). It shows who is registered and the state the server
// returned, nothing inferred: no status from the event, no consent from the
// status, no waitlist position.
//
// What reaches the page is only what identifies a registration and its state:
// the name, the email, the current status with the time of that status, the
// first registration time, a suspension marker and the current policy
// acknowledgement. Never an ID, never `cancellation_reason` (free text the
// roster does not need), never the other timestamps (a re-activated row keeps
// a stale `confirmed_at`).
//
// V1 trade-off: the endpoint has no pagination, so every returned row is
// rendered. There is no client-side paging, truncation or virtualisation,
// which would only hide rows; larger rosters need server pagination, a
// separate backend task.

export const ROSTER_STATES = {
  loading: 'Loading the registrations…',
  error: 'The registrations couldn’t be loaded.',
  empty: 'No one is registered for this event.',
}

const GROUPS = [
  { status: 'confirmed', heading: 'Confirmed' },
  { status: 'waitlisted', heading: 'Waitlisted · in waitlist order (earliest first)' },
  { status: 'cancelled', heading: 'Cancelled' },
]
const KNOWN = new Set(GROUPS.map(group => group.status))

const CANCELLED_BY = { participant: 'Cancelled by the participant', admin: 'Cancelled by an administrator' }

// The waitlist in the service's FIFO order (academy_registrations
// .list_event_registrations with status=waitlisted: waitlisted_at, then id).
// Times are compared as ISO strings with the fraction of a second padded to
// six digits, so '10:00:00', '10:00:00.25' and '10:00:00.250000' order by
// time (the last two are equal); IDs as canonical lowercase UUIDs, whose
// lexical order is their byte order. A row without waitlisted_at goes last,
// in response order (the sort is stable). The ID is a sort key only.
function timeKey(value) {
  const [whole, fraction = ''] = String(value).split('.')
  return `${whole}.${fraction.padEnd(6, '0')}`
}

function waitlistOrder(a, b) {
  if (!a.waitlisted_at || !b.waitlisted_at) return (a.waitlisted_at ? 0 : 1) - (b.waitlisted_at ? 0 : 1)
  const [left, right] = [timeKey(a.waitlisted_at), timeKey(b.waitlisted_at)]
  if (left !== right) return left < right ? -1 : 1
  return a.id < b.id ? -1 : a.id > b.id ? 1 : 0
}

// The current status and, when the row has it, the time of that status only.
function statusLine(registration, event) {
  const at = (value, prefix = '') => (value ? ` · ${prefix}${eventTime(value, event)}` : '')
  switch (registration.status) {
    case 'confirmed': return `Confirmed${at(registration.confirmed_at, 'since ')}`
    case 'waitlisted': return `Waitlisted, no place yet${at(registration.waitlisted_at, 'since ')}`
    case 'cancelled': return `${CANCELLED_BY[registration.cancelled_by] ?? 'Cancelled'}${at(registration.cancelled_at)}`
    default: return String(registration.status)
  }
}

function acknowledgementLine(acknowledgement, event) {
  if (!acknowledgement) return 'No acknowledgement record is available for this registration.'
  return `Policy acknowledged: ${acknowledgement.policy_version} · ${eventTime(acknowledgement.acknowledged_at, event)}`
}

// One registration as the page shows it. `key` is for React only and is
// never rendered.
export function rosterRow(registration, event) {
  return {
    key: registration.id,
    name: registration.user_full_name?.trim() || 'No name given',
    email: registration.user_email,
    status: statusLine(registration, event),
    registered: `First registered ${eventTime(registration.registered_at, event)}`,
    suspended: registration.participant_status === 'suspended' ? 'Academy access suspended' : null,
    acknowledgement: acknowledgementLine(registration.acknowledgement, event),
  }
}

// The groups that have rows: Confirmed and Cancelled in the response's order
// (registered_at, id), Waitlisted in waitlist order, then any status this
// console does not know, under its raw value, so no row is dropped or relabelled.
export function rosterGroups(registrations, event) {
  const known = GROUPS.map(({ status, heading }) => {
    const rows = registrations.filter(registration => registration.status === status)
    if (status === 'waitlisted') rows.sort(waitlistOrder)
    return { status, heading, rows }
  })
  const other = []
  for (const registration of registrations) {
    if (KNOWN.has(registration.status)) continue
    const status = String(registration.status)
    let group = other.find(candidate => candidate.status === status)
    if (!group) other.push(group = { status, heading: `Other status: ${status}`, rows: [] })
    group.rows.push(registration)
  }
  return [...known, ...other]
    .filter(group => group.rows.length > 0)
    .map(group => ({ ...group, rows: group.rows.map(registration => rosterRow(registration, event)) }))
}

const plural = (count, word) => `${count} ${word}${count === 1 ? '' : 's'}`

// "4 registrations: 1 confirmed, 2 waitlisted, 1 cancelled", counted from the
// returned rows; null for an empty roster, which has its own line.
export function rosterCount(registrations) {
  if (registrations.length === 0) return null
  const count = status => registrations.filter(registration => registration.status === status).length
  const other = registrations.filter(registration => !KNOWN.has(registration.status)).length
  const parts = [`${count('confirmed')} confirmed`, `${count('waitlisted')} waitlisted`, `${count('cancelled')} cancelled`]
  if (other > 0) parts.push(`${other} other`)
  return `${plural(registrations.length, 'registration')}: ${parts.join(', ')}`
}
