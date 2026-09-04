import { useEffect, useRef, useState } from 'react'
import { CalendarDays, Check, Clock3, Users } from 'lucide-react'
import {
  createAttendance,
  getSessionRoster,
  updateAcademySessionStatus,
  updateAttendance,
} from '../../api/academyOperations'
import {
  ATTENDANCE_STATUS_LABELS,
  SESSION_STATUS_LABELS,
  TIMING_LABELS,
  deriveIndiaTiming,
  formatAcademyDate,
  formatAcademyTime,
} from './operationsFormat'
import '../../pages/admin/Cohorts.css'

import { toLocalInput, attendanceCheckIn } from './attendanceDateTime'

const ATTENDANCE_OPTIONS = Object.entries(ATTENDANCE_STATUS_LABELS)

function StatusBadge({ status, attendance = false }) {
  const labels = attendance ? ATTENDANCE_STATUS_LABELS : SESSION_STATUS_LABELS
  return <span className={`ops-status ${attendance ? `attendance-${status}` : `session-${status}`}`}>{labels[status] || status}</span>
}

function AttendanceRow({ row, sessionStatus, sessionId, onSaved, busy, onBusy }) {
  const [status, setStatus] = useState(row.attendance?.status || '')
  const [notes, setNotes] = useState(row.attendance?.notes || '')
  const [checkedInAt, setCheckedInAt] = useState(toLocalInput(row.attendance?.checked_in_at))
  const [isEditing, setIsEditing] = useState(!row.attendance)
  const [isSaving, setIsSaving] = useState(false)
  const [error, setError] = useState('')
  const isCancelled = sessionStatus === 'cancelled'

  async function handleSave() {
    if (!status || isSaving || busy || isCancelled) return
    setError('')
    onBusy(true)
    setIsSaving(true)
    const payload = {
      status,
      notes: notes.trim() || null,
      checked_in_at: attendanceCheckIn(status, checkedInAt, row.attendance?.checked_in_at),
    }
    try {
      const attendance = row.attendance
        ? await updateAttendance(row.attendance.id, payload)
        : await createAttendance(sessionId, { enrollment_id: row.enrollment_id, ...payload })
      onSaved(row.enrollment_id, attendance)
      setIsEditing(false)
      if (['absent', 'excused'].includes(status)) setCheckedInAt('')
    } catch (requestError) {
      setError(requestError.message || 'Unable to save attendance.')
    } finally {
      onBusy(false)
      setIsSaving(false)
    }
  }

  return <article className="roster-row">
    <div className="roster-student"><span className="student-initial">{row.student_full_name.charAt(0).toUpperCase()}</span><div><strong>{row.student_full_name}</strong><span className={`enrollment-state ${row.enrollment_status}`}>{row.enrollment_status}</span><a href={`mailto:${row.student_email}`}>{row.student_email}</a><span>{row.student_phone}</span></div></div>
    {isCancelled ? <div className="attendance-summary"><span>{row.attendance ? ATTENDANCE_STATUS_LABELS[row.attendance.status] : "Not recorded"}</span>{row.attendance?.notes && <p>{row.attendance.notes}</p>}<span>Read-only</span></div> : !isEditing ? <div className="attendance-summary"><StatusBadge status={row.attendance?.status} attendance /><button type="button" onClick={() => setIsEditing(true)} disabled={busy || isCancelled}>Correct</button></div> : <div className="attendance-editor">
      <div className="attendance-options" role="group" aria-label={`Attendance for ${row.student_full_name}`}>
        {ATTENDANCE_OPTIONS.map(([value, label]) => <button type="button" key={value} aria-pressed={status === value} className={status === value ? `selected ${value}` : ''} onClick={() => { setStatus(value); if (['absent', 'excused'].includes(value)) setCheckedInAt('') }} disabled={busy || isSaving || isCancelled}>{label}</button>)}
      </div>
      <div className="attendance-fields">
        <label><span>Check-in <small>Optional</small></span><input type="datetime-local" value={checkedInAt} onChange={(event) => setCheckedInAt(event.target.value)} disabled={busy || isSaving || isCancelled || ['absent', 'excused'].includes(status)} /></label>
        <label><span>Notes <small>Optional</small></span><input value={notes} onChange={(event) => setNotes(event.target.value)} disabled={busy || isSaving || isCancelled} /></label>
      </div>
      {error && <span className="row-error" role="alert">{error}</span>}
      <div className="attendance-actions">{row.attendance && <button type="button" onClick={() => { setStatus(row.attendance.status); setNotes(row.attendance.notes || ''); setCheckedInAt(toLocalInput(row.attendance.checked_in_at)); setIsEditing(false); setError('') }} disabled={busy || isSaving}>Cancel</button>}<button type="button" className="save-attendance" onClick={handleSave} disabled={!status || busy || isSaving || isCancelled}>{isSaving ? 'Saving...' : row.attendance ? 'Update' : 'Save'}</button></div>
    </div>}
  </article>
}

export default function SessionWorkspace({ initialSession, cohort }) {
  const [session, setSession] = useState(initialSession)
  const [roster, setRoster] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [rosterError, setRosterError] = useState('')
  const [retry, setRetry] = useState(0)
  const [success, setSuccess] = useState('')
  const [attendanceBusy, setAttendanceBusy] = useState(false)
  const [isUpdatingStatus, setIsUpdatingStatus] = useState(false)
  const [confirmCancellation, setConfirmCancellation] = useState(false)
  const headingRef = useRef(null)

  useEffect(() => { headingRef.current?.focus() }, [])
  useEffect(() => {
    let current = true
    setIsLoading(true); setRosterError('')
    getSessionRoster(session.id).then((data) => { if (current) setRoster(data) }).catch((requestError) => { if (current) setRosterError(requestError.message || 'Unable to load attendance roster.') }).finally(() => { if (current) setIsLoading(false) })
    return () => { current = false }
  }, [session.id, retry])

  async function handleStatusChange(event) {
    const nextStatus = event.target.value
    if (nextStatus === 'cancelled') { setConfirmCancellation(true); return }
    setConfirmCancellation(false)
    await saveSessionStatus(nextStatus)
  }

  async function saveSessionStatus(nextStatus) {
    if (attendanceBusy || isUpdatingStatus) return
    setConfirmCancellation(false)
    setError(''); setSuccess(''); setIsUpdatingStatus(true)
    try {
      const updated = await updateAcademySessionStatus(session.id, nextStatus)
      setSession(updated)
      setSuccess(`Session marked ${SESSION_STATUS_LABELS[nextStatus].toLowerCase()}.`)
    } catch (requestError) { setError(requestError.message || 'Unable to update session status.') } finally { setIsUpdatingStatus(false) }
  }

  function handleAttendanceSaved(enrollmentId, attendance) {
    setRoster((current) => current.map((row) => row.enrollment_id === enrollmentId ? { ...row, attendance } : row))
    setSuccess(`Attendance saved for ${roster.find((row) => row.enrollment_id === enrollmentId)?.student_full_name}.`)
  }

  const timing = deriveIndiaTiming(session)
  return <div className="session-workspace">
    <div className="session-title-row"><div><span className="page-kicker">ACADEMY SESSION</span><h1 ref={headingRef} tabIndex="-1">{session.title}</h1><p>{cohort.name} · {cohort.city}</p></div><div className="workspace-statuses"><StatusBadge status={session.status} /><span className={`ops-status timing-${timing}`}>{TIMING_LABELS[timing]}</span></div></div>
    <div className="session-facts"><span><CalendarDays size={16} />{formatAcademyDate(session.session_date)}</span><span><Clock3 size={16} />{formatAcademyTime(session.start_time)}–{formatAcademyTime(session.end_time)}</span></div>
    {session.notes && <div className="session-notes"><span>Notes</span><p>{session.notes}</p></div>}
    <label className="session-status-control"><span>Session status</span><select value={session.status} onChange={handleStatusChange} disabled={isUpdatingStatus || attendanceBusy}>{Object.entries(SESSION_STATUS_LABELS).map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select><small>{isUpdatingStatus ? 'Updating...' : 'Status changes follow the existing reversible workflow.'}</small></label>
    {confirmCancellation && <div className="ops-alert" role="group" aria-labelledby="cancel-session-title" aria-describedby="cancel-session-description"><strong id="cancel-session-title">Cancel this session?</strong><p id="cancel-session-description">Attendance entry and correction will be unavailable while cancelled. The session can be reopened later.</p><button type="button" onClick={() => setConfirmCancellation(false)}>Keep Session</button><button type="button" onClick={() => saveSessionStatus('cancelled')}>Cancel Session</button></div>}
    {error && <div className="ops-alert error" role="alert">{error}</div>}
    {success && <div className="ops-alert success" role="status" aria-live="polite"><Check size={15} />{success}</div>}
    {session.status === 'cancelled' && <div className="cancelled-notice" role="note">This session is cancelled. Attendance is read-only.</div>}
    <section className="attendance-section" aria-busy={isLoading}><div className="section-heading"><div><span>ROSTER</span><h2>Attendance</h2></div><span>{isLoading || rosterError ? '—' : roster.length} roster {roster.length === 1 ? 'entry' : 'entries'}</span></div>
      {isLoading ? <div className="ops-loading" role="status">Loading roster...</div> : rosterError ? <div role="alert">{rosterError} <button type="button" onClick={() => setRetry(n => n + 1)}>Retry</button></div> : roster.length === 0 ? <div className="ops-empty"><Users size={24} /><h3>No roster entries</h3><p>Active students and historical attendance will appear here.</p></div> : <div className="roster-list">{roster.map((row) => <AttendanceRow key={row.enrollment_id} row={row} sessionStatus={session.status} sessionId={session.id} busy={attendanceBusy || isUpdatingStatus || confirmCancellation} onBusy={setAttendanceBusy} onSaved={handleAttendanceSaved} />)}</div>}
    </section>
  </div>
}
