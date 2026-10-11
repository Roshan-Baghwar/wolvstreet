import { Temporal } from 'temporal-polyfill'
import { parseInstant } from '../../api/academy.js'
import { parts } from '../home/eventFormat.js'

// Event-zone wall-clock time for the admin console (Milestone B-2a, Issue
// #106). An admin enters a time as it reads in the event's (or session's)
// IANA zone; it is converted with Temporal (temporal-polyfill, pinned; never
// installed globally) to the instant the backend stores, sent as ISO with
// `Z`. The browser's own timezone never takes part: a <input
// type="datetime-local"> is read only as its string value.
//
// A wall time that does not exist in the zone (a DST gap) is refused, and
// one that occurs twice (a DST overlap) has two instants, between which the
// admin must choose: nothing is guessed.

const WALL = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/
const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

export function isZone(zone) {
  try {
    Temporal.Now.instant().toZonedDateTimeISO(zone)
    return true
  } catch {
    return false
  }
}

// The backend's instant (naive UTC) as 'YYYY-MM-DDTHH:mm' in `zone`, for
// prefilling a datetime-local field; '' without a valid instant or zone.
export function wallTimeOf(value, zone) {
  const date = parseInstant(value)
  if (!date || !isZone(zone)) return ''
  return Temporal.Instant.fromEpochMilliseconds(date.getTime()).toZonedDateTimeISO(zone).toPlainDateTime()
    .toString({ smallestUnit: 'minute' })
}

const dateWords = plain => `${WEEKDAYS[plain.dayOfWeek - 1]} ${plain.day} ${MONTHS[plain.month - 1]} ${plain.year}`
const pad = value => String(value).padStart(2, '0')

// How one instant reads: "Sun 1 Nov 2026, 01:30 GMT-4", in `zone`.
function instantWords(epochMs, zone) {
  const s = parts(new Date(epochMs), zone)
  return `${s.weekday} ${s.day} ${s.month} ${s.year}, ${s.hour}:${s.minute} ${s.timeZoneName}`
}

function utcWords(epochMs, plain) {
  const utc = Temporal.Instant.fromEpochMilliseconds(epochMs).toZonedDateTimeISO('UTC')
  const time = `${pad(utc.hour)}:${pad(utc.minute)} UTC`
  return utc.day === plain.day && utc.month === plain.month ? time : `${time} on ${dateWords(utc)}`
}

// What `wall` means in `zone`:
//   { kind: 'empty' }                      nothing entered
//   { kind: 'invalid' }                    not a date and time
//   { kind: 'invalid-zone' }               the zone is unknown to this browser
//   { kind: 'ok', iso, epochMs }           one instant
//   { kind: 'gap', message }               the time does not exist (refused)
//   { kind: 'overlap', options: [{ iso, epochMs, label } × 2] }
//                                          the time occurs twice; choose one
export function resolveWallTime(wall, zone) {
  if (!wall) return { kind: 'empty' }
  if (!WALL.test(wall)) return { kind: 'invalid' }
  if (!isZone(zone)) return { kind: 'invalid-zone' }
  let plain
  try {
    plain = Temporal.PlainDateTime.from(wall, { overflow: 'reject' })
  } catch {
    return { kind: 'invalid' }
  }
  const earlier = plain.toZonedDateTime(zone, { disambiguation: 'earlier' })
  const later = plain.toZonedDateTime(zone, { disambiguation: 'later' })
  if (earlier.epochMilliseconds === later.epochMilliseconds) {
    return { kind: 'ok', iso: earlier.toInstant().toString(), epochMs: earlier.epochMilliseconds }
  }
  // Two candidates: a gap if the wall time does not survive the round trip.
  if (!earlier.toPlainDateTime().equals(plain) && !later.toPlainDateTime().equals(plain)) {
    return {
      kind: 'gap',
      message: `${pad(plain.hour)}:${pad(plain.minute)} on ${dateWords(plain)} doesn’t exist in ${zone}: the clocks go forward then. Choose another time.`,
    }
  }
  const option = (zoned, which) => ({
    iso: zoned.toInstant().toString(),
    epochMs: zoned.epochMilliseconds,
    label: `${instantWords(zoned.epochMilliseconds, zone)}, the ${which} occurrence (${utcWords(zoned.epochMilliseconds, plain)})`,
  })
  return { kind: 'overlap', options: [option(earlier, 'first'), option(later, 'second')] }
}

// The instant a time field stands for, given the overlap choice (an ISO
// string, or ''): { iso, epochMs } or { error } in words, or { empty: true }.
export function fieldInstant(wall, zone, choice = '') {
  const resolved = resolveWallTime(wall, zone)
  switch (resolved.kind) {
    case 'empty': return { empty: true }
    case 'ok': return { iso: resolved.iso, epochMs: resolved.epochMs }
    case 'gap': return { error: resolved.message }
    case 'overlap': {
      const chosen = resolved.options.find(option => option.iso === choice)
      return chosen ? { iso: chosen.iso, epochMs: chosen.epochMs } : { error: 'This time occurs twice: choose which one.' }
    }
    case 'invalid-zone': return { error: `${zone} isn’t a timezone this browser knows, so this time can’t be read.` }
    default: return { error: 'Enter a date and time.' }
  }
}

// The epoch milliseconds of a backend instant, or null.
export function epochOf(value) {
  return parseInstant(value)?.getTime() ?? null
}
