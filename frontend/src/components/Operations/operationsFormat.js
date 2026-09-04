export const SESSION_STATUS_LABELS = { scheduled: 'Scheduled', completed: 'Completed', cancelled: 'Cancelled' }
export const ATTENDANCE_STATUS_LABELS = { present: 'Present', late: 'Late', absent: 'Absent', excused: 'Excused' }
export const ATTENDANCE_STATE_LABELS = { not_started: 'Not Started', partial: 'Partial', complete: 'Complete', no_roster: 'No Roster', not_applicable: 'Not Applicable' }
export const TIMING_LABELS = { upcoming: 'Upcoming', in_progress: 'In Progress', ended: 'Ended' }

export function formatAcademyDate(value) {
  return new Intl.DateTimeFormat('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }).format(new Date(`${value}T00:00:00`))
}

export function formatAcademyTime(value) {
  const [hour, minute] = value.split(':').map(Number)
  return new Intl.DateTimeFormat('en-IN', { hour: 'numeric', minute: '2-digit', hour12: true }).format(new Date(2000, 0, 1, hour, minute))
}

export function deriveIndiaTiming(session) {
  const parts = Object.fromEntries(new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Kolkata', year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
  }).formatToParts(new Date()).filter((part) => part.type !== 'literal').map((part) => [part.type, part.value]))
  const today = `${parts.year}-${parts.month}-${parts.day}`
  const nowTime = `${parts.hour}:${parts.minute}:${parts.second}`
  if (session.session_date > today || (session.session_date === today && session.start_time > nowTime)) return 'upcoming'
  if (session.session_date < today || (session.session_date === today && session.end_time <= nowTime)) return 'ended'
  return 'in_progress'
}
