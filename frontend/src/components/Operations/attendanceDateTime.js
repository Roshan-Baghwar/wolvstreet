// API timestamps without an offset are UTC, matching the backend's legacy columns.
export function utcInstant(value) {
  return new Date(/[Zz]|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`)
}

export function formatAttendanceCheckIn(value) {
  return value ? new Intl.DateTimeFormat('en-GB', {
    day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
  }).format(utcInstant(value)) : '—'
}

export function toLocalInput(value) {
  if (!value) return ''
  const date = utcInstant(value)
  const pad = n => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

export function attendanceCheckIn(status, input, original) {
  if (!['present', 'late'].includes(status) || !input) return null
  // Preserve seconds/milliseconds when only notes or attendance status changed.
  if (original && input === toLocalInput(original)) return utcInstant(original).toISOString()
  return new Date(input).toISOString()
}
