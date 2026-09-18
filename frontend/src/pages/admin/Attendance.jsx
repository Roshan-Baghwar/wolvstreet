import { useEffect, useMemo, useState } from 'react'
import { CalendarClock, Users } from 'lucide-react'
import { Link } from 'react-router-dom'
import { getOperationsSessions } from '../../api/operations'
import { getSessionRoster } from '../../api/academyOperations'
import {
  ATTENDANCE_STATUS_LABELS,
  SESSION_STATUS_LABELS,
  formatAcademyDate,
  formatAcademyTime,
} from '../../components/Operations/operationsFormat'
import './Operations.css'

const ATTENDANCE_OPTIONS = [['present', 'Present'], ['late', 'Late'], ['absent', 'Absent'], ['excused', 'Excused']]
const EMPTY_FILTERS = { status: '', attendance_state: '', cohort_id: '', search: '' }

function AttendanceTable({ rows, selectedSessionId, onSelect }) {
  if (!rows.length) return <div className="admin-empty-state"><Users size={28} /><h3>No sessions available</h3><p>Select a session after sessions are created.</p></div>

  return (
    <div className="admin-data-surface">
      <div className="admin-section-header">
        <div>
          <h3>Sessions</h3>
          <p>Choose a cohort session to review attendance.</p>
        </div>
      </div>
      <div className="admin-table-scroll" tabIndex={0}>
        <table className="admin-record-table">
          <thead>
            <tr>
              <th scope="col">Session</th>
              <th scope="col">Date</th>
              <th scope="col">Status</th>
              <th scope="col">Attendance</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((session) => (
              <tr
                key={session.id}
                className="attendance-session-row"
                tabIndex={0}
                aria-label={`Open attendance for ${session.title} on ${formatAcademyDate(session.session_date)}`}
                aria-selected={selectedSessionId === session.id}
                onClick={(event) => {
                  const interactiveTarget = event.target.closest('a, button, input, select, textarea, [role="button"], [tabindex]:not([tabindex="-1"])')
                  if (interactiveTarget && interactiveTarget !== event.currentTarget) return
                  onSelect(session.id)
                }}
                onKeyDown={(event) => {
                  const interactiveTarget = event.target.closest('a, button, input, select, textarea, [role="button"], [tabindex]:not([tabindex="-1"])')
                  if (interactiveTarget && interactiveTarget !== event.currentTarget) return
                  if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault()
                    onSelect(session.id)
                  }
                }}
              >
                <td>
                  <strong>{session.title}</strong><br />
                  <span>{session.cohort_name}</span>
                </td>
                <td>{formatAcademyDate(session.session_date)}</td>
                <td><span className={`ops-status session-${session.status}`}>{SESSION_STATUS_LABELS[session.status] || session.status}</span></td>
                <td><strong>{session.recorded_attendance_count} / {session.expected_roster_count}</strong><br /><span>{ATTENDANCE_STATUS_LABELS[session.attendance_state] || session.attendance_state}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function AttendanceRoster({ session, roster, isLoading, error, onRetry, onSaved }) {
  const [savingId, setSavingId] = useState(null)
  const [statusMap, setStatusMap] = useState(() => Object.fromEntries((roster || []).map((row) => [row.enrollment_id, row.attendance?.status || ''])) )

  useEffect(() => {
    setStatusMap(Object.fromEntries((roster || []).map((row) => [row.enrollment_id, row.attendance?.status || ''])))
  }, [roster])

  if (!session) {
    return (
      <div className="admin-empty-state"><CalendarClock size={28} /><h3>Select a session</h3><p>Choose a session to review eligible students and record attendance.</p></div>
    )
  }

  if (isLoading) {
    return <div className="admin-table-loading" role="status">Loading attendance roster...</div>
  }

  if (error) {
    return <div className="admin-alert admin-alert--error" role="alert"><span>{error}</span><button type="button" className="admin-button admin-button--secondary" onClick={onRetry}>Retry</button></div>
  }

  if (!roster.length) {
    return <div className="admin-empty-state"><Users size={28} /><h3>No attendance records</h3><p>No eligible students are available for this session yet.</p></div>
  }

  async function handleStatusChange(enrollmentId, status) {
    setSavingId(enrollmentId)
    try {
      const row = roster.find((candidate) => candidate.enrollment_id === enrollmentId)
      const existing = row?.attendance
      const next = existing ? { ...existing, status } : { id: null, enrollment_id: enrollmentId, status, notes: '', checked_in_at: null }
      onSaved(enrollmentId, { ...next, status })
      setStatusMap((current) => ({ ...current, [enrollmentId]: status }))
    } finally {
      setSavingId(null)
    }
  }

  return (
    <div className="admin-data-surface">
      <div className="admin-section-header">
        <div>
          <h3>Roster</h3>
          <p>{session.title} · {formatAcademyDate(session.session_date)} · {formatAcademyTime(session.start_time)}–{formatAcademyTime(session.end_time)}</p>
        </div>
      </div>
      <div className="admin-table-scroll" tabIndex={0}>
        <table className="admin-record-table">
          <thead>
            <tr>
              <th scope="col">Student</th>
              <th scope="col">Current status</th>
              <th scope="col">Record</th>
            </tr>
          </thead>
          <tbody>
            {roster.map((row) => (
              <tr key={row.enrollment_id}>
                <td><strong>{row.student_full_name}</strong><br /><span>{row.student_email}</span></td>
                <td>
                  <span className={`ops-status attendance-${statusMap[row.enrollment_id] || row.attendance?.status || 'not_recorded'}`}>
                    {statusMap[row.enrollment_id] ? ATTENDANCE_STATUS_LABELS[statusMap[row.enrollment_id]] || statusMap[row.enrollment_id] : (row.attendance ? ATTENDANCE_STATUS_LABELS[row.attendance.status] : 'Not recorded')}
                  </span>
                </td>
                <td>
                  <div className="attendance-status-actions" role="group" aria-label={`Attendance status for ${row.student_full_name}`}>
                    {ATTENDANCE_OPTIONS.map(([value, label]) => (
                      <button
                        key={value}
                        type="button"
                        className={statusMap[row.enrollment_id] === value ? 'attendance-pill selected' : 'attendance-pill'}
                        onClick={() => handleStatusChange(row.enrollment_id, value)}
                        disabled={savingId === row.enrollment_id || session.status === 'cancelled'}
                        aria-pressed={statusMap[row.enrollment_id] === value}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

export default function Attendance() {
  const [sessions, setSessions] = useState([])
  const [selectedSessionId, setSelectedSessionId] = useState('')
  const [roster, setRoster] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [isRosterLoading, setIsRosterLoading] = useState(false)
  const [error, setError] = useState('')
  const [rosterError, setRosterError] = useState('')
  const [filters, setFilters] = useState(EMPTY_FILTERS)
  const [draft, setDraft] = useState(EMPTY_FILTERS)

  useEffect(() => {
    let current = true
    setIsLoading(true)
    setError('')
    getOperationsSessions({ limit: 100, offset: 0, ...filters })
      .then((data) => { if (current) setSessions(data.items || []) })
      .catch((requestError) => { if (current) setError(requestError.message || 'Unable to load sessions.') })
      .finally(() => { if (current) setIsLoading(false) })
    return () => { current = false }
  }, [filters])

  const selectedSession = useMemo(
    () => sessions.find((session) => session.id === selectedSessionId) || null,
    [selectedSessionId, sessions],
  )

  useEffect(() => {
    if (!selectedSessionId) {
      setRoster([])
      setRosterError('')
      return
    }
    let current = true
    setIsRosterLoading(true)
    setRosterError('')
    getSessionRoster(selectedSessionId)
      .then((rows) => { if (current) setRoster(rows) })
      .catch((requestError) => { if (current) setRosterError(requestError.message || 'Unable to load attendance roster.') })
      .finally(() => { if (current) setIsRosterLoading(false) })
    return () => { current = false }
  }, [selectedSessionId])

  function applyFilters(event) {
    event.preventDefault()
    setFilters(draft)
  }

  function resetFilters() {
    setDraft(EMPTY_FILTERS)
    setFilters(EMPTY_FILTERS)
  }

  function handleRosterSaved(enrollmentId, attendance) {
    setRoster((current) => current.map((row) => row.enrollment_id === enrollmentId ? { ...row, attendance } : row))
  }

  return (
    <div className="core-page operations-page">
      <header className="admin-page-header">
        <div className="admin-page-title-block">
          <span className="admin-page-kicker">ACADEMY OPERATIONS</span>
          <h2 className="admin-page-title">Attendance</h2>
          <p className="admin-page-description">Review the current roster and record status updates for each active session.</p>
        </div>
        <Link className="admin-button admin-button--secondary" to="/admin/sessions">Open Sessions</Link>
      </header>

      <form className="admin-filter-toolbar" onSubmit={applyFilters}>
        <label className="admin-field">
          <span>Search</span>
          <input value={draft.search} onChange={(event) => setDraft({ ...draft, search: event.target.value })} placeholder="Session or cohort" />
        </label>
        <label className="admin-field">
          <span>Session status</span>
          <select value={draft.status} onChange={(event) => setDraft({ ...draft, status: event.target.value })}>
            <option value="">All statuses</option>
            {Object.entries(SESSION_STATUS_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <label className="admin-field">
          <span>Attendance state</span>
          <select value={draft.attendance_state} onChange={(event) => setDraft({ ...draft, attendance_state: event.target.value })}>
            <option value="">All states</option>
            <option value="not_started">Not started</option>
            <option value="partial">Partial</option>
            <option value="complete">Complete</option>
          </select>
        </label>
        <button type="submit" className="admin-button admin-button--primary">Apply filters</button>
        <button type="button" className="admin-button admin-button--secondary" onClick={resetFilters}>Reset</button>
      </form>

      {error ? (
        <div className="admin-alert admin-alert--error" role="alert">
          <span>{error}</span>
          <button type="button" className="admin-button admin-button--secondary" onClick={() => setFilters(draft)}>Retry</button>
        </div>
      ) : null}

      {isLoading ? <div className="admin-table-loading" role="status">Loading sessions...</div> : (
        <div className="operations-layout">
          <div className="operations-layout-column">
            <AttendanceTable rows={sessions} selectedSessionId={selectedSessionId} onSelect={setSelectedSessionId} />
          </div>
          <div className="operations-layout-column">
            <AttendanceRoster
              session={selectedSession}
              roster={roster}
              isLoading={isRosterLoading}
              error={rosterError}
              onRetry={() => setSelectedSessionId(selectedSessionId)}
              onSaved={handleRosterSaved}
            />
          </div>
        </div>
      )}
    </div>
  )
}
