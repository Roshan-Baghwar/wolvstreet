import { useEffect, useMemo, useState } from 'react'
import {
  ArrowLeft, CalendarDays, Check, ChevronRight, Clock3, MapPin,
  Plus, Users, X,
} from 'lucide-react'
import { useSearchParams } from 'react-router-dom'
import { createCohort, getCohorts, getCohortSummaries, getCohortSummary, updateCohort } from '../../api/cohorts'
import {
  createAttendance, createCohortSession, getCohortSessions,
  getSessionRoster, updateAcademySessionStatus, updateAttendance,
} from '../../api/academyOperations'
import './Cohorts.css'

const ATTENDANCE_OPTIONS = [
  ['present', 'Present'], ['absent', 'Absent'], ['late', 'Late'], ['excused', 'Excused'],
]

const SESSION_STATUS_LABELS = {
  scheduled: 'Scheduled', completed: 'Completed', cancelled: 'Cancelled',
}

function formatDate(value) {
  if (!value) return '—'
  const date = new Date(`${value}T00:00:00`)
  return new Intl.DateTimeFormat('en-GB', {
    day: '2-digit', month: 'short', year: 'numeric',
  }).format(date)
}

function formatTime(value) {
  if (!value) return '—'
  const [hour, minute] = value.split(':').map(Number)
  const date = new Date(2000, 0, 1, hour, minute)
  return new Intl.DateTimeFormat('en-IN', {
    hour: 'numeric', minute: '2-digit', hour12: true,
  }).format(date)
}

function StatusBadge({ status, attendance = false }) {
  const label = status
    ? (attendance ? ATTENDANCE_OPTIONS.find(([value]) => value === status)?.[1] : SESSION_STATUS_LABELS[status])
    : 'Not Marked'
  return <span className={`ops-status ${attendance ? 'attendance-' : 'session-'}${status || 'unmarked'}`}>{label}</span>
}

function CohortForm({ cohort, onSaved, onCancel }) {
  const [form, setForm] = useState({
    name: cohort?.name || '', city: cohort?.city || '',
    start_date: cohort?.start_date || '', end_date: cohort?.end_date || '',
    capacity: cohort?.capacity ?? '',
  })
  const [error, setError] = useState('')
  const [isSaving, setIsSaving] = useState(false)
  const isEditing = Boolean(cohort)

  function updateField(event) {
    setForm((current) => ({ ...current, [event.target.name]: event.target.value }))
  }

  async function handleSubmit(event) {
    event.preventDefault()
    if (isSaving) return
    setError('')
    if (!form.name.trim() || !form.city.trim() || !form.start_date || !form.end_date) {
      setError('Complete the cohort name, city, start date, and end date.')
      return
    }
    if (form.end_date < form.start_date) {
      setError('End date must be on or after the start date.')
      return
    }
    if (form.capacity !== '' && (!Number.isInteger(Number(form.capacity)) || Number(form.capacity) <= 0)) {
      setError('Capacity must be a positive whole number.')
      return
    }
    setIsSaving(true)
    try {
      const payload = {
        ...form, name: form.name.trim(), city: form.city.trim(),
        capacity: form.capacity === '' ? null : Number(form.capacity),
      }
      const saved = isEditing
        ? await updateCohort(cohort.id, payload)
        : await createCohort(payload)
      onSaved(saved)
    } catch (requestError) {
      setError(requestError.message || `Unable to ${isEditing ? 'update' : 'create'} this cohort.`)
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <form className="cohort-management-form" onSubmit={handleSubmit}>
      {error && <div className="ops-alert error form-wide" role="alert">{error}</div>}
      <label className="form-wide"><span>Cohort Name</span><input name="name" value={form.name} onChange={updateField} disabled={isSaving} required placeholder="e.g. Ranchi — Sep 2026" autoFocus /></label>
      <label><span>City</span><input name="city" value={form.city} onChange={updateField} disabled={isSaving} required placeholder="e.g. Ranchi" /></label>
      <label><span>Capacity <small>Optional</small></span><input type="number" name="capacity" min="1" step="1" value={form.capacity} onChange={updateField} disabled={isSaving} placeholder="No limit" /></label>
      <label><span>Start Date</span><input type="date" name="start_date" value={form.start_date} onChange={updateField} disabled={isSaving} required /></label>
      <label><span>End Date</span><input type="date" name="end_date" min={form.start_date} value={form.end_date} onChange={updateField} disabled={isSaving} required /></label>
      <div className="form-actions form-wide"><button type="button" className="secondary-button" onClick={onCancel} disabled={isSaving}>Cancel</button><button type="submit" className="primary-button" disabled={isSaving}>{isSaving ? (isEditing ? 'Saving...' : 'Creating...') : (isEditing ? 'Save Changes' : 'Create Cohort')}</button></div>
    </form>
  )
}

function CreateSessionForm({ cohort, onCreated, onCancel }) {
  const [form, setForm] = useState({ title: '', session_date: '', start_time: '', end_time: '', notes: '' })
  const [error, setError] = useState('')
  const [isCreating, setIsCreating] = useState(false)

  function updateField(event) {
    setForm((current) => ({ ...current, [event.target.name]: event.target.value }))
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    if (!form.title.trim() || !form.session_date || !form.start_time || !form.end_time) {
      setError('Complete the title, date, start time, and end time.')
      return
    }
    if (form.end_time <= form.start_time) {
      setError('End time must be later than start time.')
      return
    }
    setIsCreating(true)
    try {
      const created = await createCohortSession(cohort.id, {
        ...form, title: form.title.trim(), notes: form.notes.trim() || null,
      })
      onCreated(created)
    } catch (requestError) {
      setError(requestError.message || 'Unable to create this session.')
    } finally {
      setIsCreating(false)
    }
  }

  return (
    <form className="session-create-form" onSubmit={handleSubmit}>
      <div className="section-heading"><div><span>NEW SESSION</span><h3>Create Session</h3></div><button type="button" onClick={onCancel} aria-label="Close form"><X size={18} /></button></div>
      {error && <div className="ops-alert error" role="alert">{error}</div>}
      <label className="form-wide"><span>Session title</span><input name="title" value={form.title} onChange={updateField} disabled={isCreating} placeholder="e.g. Market Structure" /></label>
      <label><span>Date</span><input type="date" name="session_date" min={cohort.start_date} max={cohort.end_date} value={form.session_date} onChange={updateField} disabled={isCreating} /></label>
      <label><span>Start time</span><input type="time" name="start_time" value={form.start_time} onChange={updateField} disabled={isCreating} /></label>
      <label><span>End time</span><input type="time" name="end_time" value={form.end_time} onChange={updateField} disabled={isCreating} /></label>
      <label className="form-wide"><span>Notes <small>Optional</small></span><textarea name="notes" rows="3" value={form.notes} onChange={updateField} disabled={isCreating} placeholder="Room, preparation, or agenda notes" /></label>
      <div className="form-actions form-wide"><button type="button" className="secondary-button" onClick={onCancel} disabled={isCreating}>Cancel</button><button type="submit" className="primary-button" disabled={isCreating}>{isCreating ? 'Creating...' : 'Create Session'}</button></div>
    </form>
  )
}

function AttendanceRow({ row, sessionStatus, onSaved }) {
  const [status, setStatus] = useState(row.attendance?.status || '')
  const [notes, setNotes] = useState(row.attendance?.notes || '')
  const [checkedInAt, setCheckedInAt] = useState(row.attendance?.checked_in_at?.slice(0, 16) || '')
  const [isEditing, setIsEditing] = useState(!row.attendance)
  const [isSaving, setIsSaving] = useState(false)
  const [error, setError] = useState('')
  const isCancelled = sessionStatus === 'cancelled'

  async function handleSave() {
    if (!status || isSaving || isCancelled) return
    setError('')
    setIsSaving(true)
    const payload = {
      status,
      notes: notes.trim() || null,
      checked_in_at: ['present', 'late'].includes(status) && checkedInAt
        ? new Date(checkedInAt).toISOString() : null,
    }
    try {
      const attendance = row.attendance
        ? await updateAttendance(row.attendance.id, payload)
        : await createAttendance(row.attendance_session_id, { enrollment_id: row.enrollment_id, ...payload })
      onSaved(row.enrollment_id, attendance)
      setIsEditing(false)
      if (['absent', 'excused'].includes(status)) setCheckedInAt('')
    } catch (requestError) {
      setError(requestError.message || 'Unable to save attendance.')
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <article className="roster-row">
      <div className="roster-student"><span className="student-initial">{row.student_full_name.charAt(0).toUpperCase()}</span><div><strong>{row.student_full_name}</strong><span className={`enrollment-state ${row.enrollment_status}`}>{row.enrollment_status}</span><a href={`mailto:${row.student_email}`}>{row.student_email}</a><span>{row.student_phone}</span></div></div>
      {!isEditing ? (
        <div className="attendance-summary"><StatusBadge status={row.attendance?.status} attendance /><button type="button" onClick={() => setIsEditing(true)} disabled={isCancelled}>Correct</button></div>
      ) : (
        <div className="attendance-editor">
          <div className="attendance-options" role="group" aria-label={`Attendance for ${row.student_full_name}`}>
            {ATTENDANCE_OPTIONS.map(([value, label]) => <button type="button" key={value} className={status === value ? `selected ${value}` : ''} onClick={() => { setStatus(value); if (['absent', 'excused'].includes(value)) setCheckedInAt('') }} disabled={isSaving || isCancelled}>{label}</button>)}
          </div>
          <div className="attendance-fields">
            <label><span>Check-in <small>Optional</small></span><input type="datetime-local" value={checkedInAt} onChange={(event) => setCheckedInAt(event.target.value)} disabled={isSaving || isCancelled || ['absent', 'excused'].includes(status)} /></label>
            <label><span>Notes <small>Optional</small></span><input value={notes} onChange={(event) => setNotes(event.target.value)} disabled={isSaving || isCancelled} /></label>
          </div>
          {error && <span className="row-error" role="alert">{error}</span>}
          <div className="attendance-actions">{row.attendance && <button type="button" onClick={() => { setStatus(row.attendance.status); setNotes(row.attendance.notes || ''); setCheckedInAt(row.attendance.checked_in_at?.slice(0, 16) || ''); setIsEditing(false); setError('') }} disabled={isSaving}>Cancel</button>}<button type="button" className="save-attendance" onClick={handleSave} disabled={!status || isSaving || isCancelled}>{isSaving ? 'Saving...' : row.attendance ? 'Update' : 'Save'}</button></div>
        </div>
      )}
    </article>
  )
}

function SessionDetail({ session, cohort, onClose, onSessionUpdated }) {
  const [roster, setRoster] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [isUpdatingStatus, setIsUpdatingStatus] = useState(false)

  useEffect(() => {
    let current = true
    getSessionRoster(session.id).then((data) => {
      if (current) setRoster(data.map((row) => ({ ...row, attendance_session_id: session.id })))
    }).catch((requestError) => {
      if (current) setError(requestError.message || 'Unable to load attendance roster.')
    }).finally(() => { if (current) setIsLoading(false) })
    return () => { current = false }
  }, [session.id])

  async function handleStatusChange(event) {
    const nextStatus = event.target.value
    setError(''); setSuccess(''); setIsUpdatingStatus(true)
    try {
      const updated = await updateAcademySessionStatus(session.id, nextStatus)
      onSessionUpdated(updated)
      setSuccess(`Session marked ${SESSION_STATUS_LABELS[nextStatus].toLowerCase()}.`)
    } catch (requestError) {
      setError(requestError.message || 'Unable to update session status.')
    } finally { setIsUpdatingStatus(false) }
  }

  function handleAttendanceSaved(enrollmentId, attendance) {
    setRoster((current) => current.map((row) => row.enrollment_id === enrollmentId ? { ...row, attendance } : row))
    setSuccess(`Attendance saved for ${roster.find((row) => row.enrollment_id === enrollmentId)?.student_full_name}.`)
  }

  return (
    <div className="ops-panel-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <aside className="ops-detail-panel session-detail-panel" role="dialog" aria-modal="true" aria-labelledby="session-title">
        <header className="ops-panel-header"><button type="button" className="back-button" onClick={onClose}><ArrowLeft size={17} /> Sessions</button><button type="button" className="close-button" onClick={onClose} aria-label="Close session"><X size={19} /></button></header>
        <div className="ops-panel-content">
          <div className="session-title-row"><div><span className="page-kicker">ACADEMY SESSION</span><h2 id="session-title">{session.title}</h2><p>{cohort.name} · {cohort.city}</p></div><StatusBadge status={session.status} /></div>
          <div className="session-facts"><span><CalendarDays size={16} />{formatDate(session.session_date)}</span><span><Clock3 size={16} />{formatTime(session.start_time)}–{formatTime(session.end_time)}</span></div>
          {session.notes && <div className="session-notes"><span>Notes</span><p>{session.notes}</p></div>}
          <label className="session-status-control"><span>Session status</span><select value={session.status} onChange={handleStatusChange} disabled={isUpdatingStatus}>{Object.entries(SESSION_STATUS_LABELS).map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select><small>{isUpdatingStatus ? 'Updating...' : 'Attendance remains reviewable after completion.'}</small></label>
          {error && <div className="ops-alert error" role="alert">{error}</div>}
          {success && <div className="ops-alert success" role="status"><Check size={15} />{success}</div>}
          {session.status === 'cancelled' && <div className="cancelled-notice">This session is cancelled. Attendance is read-only.</div>}
          <section className="attendance-section"><div className="section-heading"><div><span>ROSTER</span><h3>Attendance</h3></div><span>{roster.length} roster {roster.length === 1 ? 'entry' : 'entries'}</span></div>
            {isLoading ? <div className="ops-loading" role="status">Loading roster...</div> : roster.length === 0 ? <div className="ops-empty"><Users size={24} /><h4>No roster entries</h4><p>Active students and historical attendance will appear here.</p></div> : <div className="roster-list">{roster.map((row) => <AttendanceRow key={row.enrollment_id} row={row} sessionStatus={session.status} onSaved={handleAttendanceSaved} />)}</div>}
          </section>
        </div>
      </aside>
    </div>
  )
}

function CohortDetail({ cohort, summary, onClose, onUpdated }) {
  const [sessions, setSessions] = useState([])
  const [selectedSessionId, setSelectedSessionId] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [showCreate, setShowCreate] = useState(false)
  const [showEdit, setShowEdit] = useState(false)

  useEffect(() => {
    let current = true
    getCohortSessions(cohort.id).then((data) => { if (current) setSessions(data) }).catch((requestError) => { if (current) setError(requestError.message || 'Unable to load cohort sessions.') }).finally(() => { if (current) setIsLoading(false) })
    return () => { current = false }
  }, [cohort.id])

  const selectedSession = sessions.find((item) => item.id === selectedSessionId)
  function handleCreated(created) {
    setSessions((current) => [...current, created].sort((a, b) => `${a.session_date}${a.start_time}`.localeCompare(`${b.session_date}${b.start_time}`)))
    setShowCreate(false); setSuccess('Session created successfully.'); setError('')
  }


  function handleUpdated(updated) {
    onUpdated(updated)
    setShowEdit(false)
    setSuccess('Cohort updated successfully.')
    setError('')
  }

  return (
    <div className="ops-panel-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <aside className="ops-detail-panel" role="dialog" aria-modal="true" aria-labelledby="cohort-title">
        <header className="ops-panel-header"><span>COHORT DETAILS</span><button type="button" className="close-button" onClick={onClose} aria-label="Close cohort"><X size={19} /></button></header>
        <div className="ops-panel-content">
          <div className="cohort-detail-title"><div><h2 id="cohort-title">{cohort.name}</h2><p><MapPin size={15} />{cohort.city}</p></div><button type="button" className="secondary-button" onClick={() => { setShowEdit(true); setSuccess('') }}>Edit Cohort</button></div>
          {showEdit && <CohortForm cohort={cohort} onSaved={handleUpdated} onCancel={() => setShowEdit(false)} />}
          <dl className="cohort-facts"><div><dt>Starts</dt><dd>{formatDate(cohort.start_date)}</dd></div><div><dt>Ends</dt><dd>{formatDate(cohort.end_date)}</dd></div><div><dt>Enrollment</dt><dd>{summary ? (cohort.capacity == null ? `${summary.enrollment_count} enrolled` : `${summary.enrollment_count} / ${cohort.capacity}`) : 'Loading...'}</dd></div><div><dt>Active</dt><dd>{summary ? summary.active_enrollment_count : '—'}</dd></div></dl>
          {error && <div className="ops-alert error" role="alert">{error}</div>}
          {success && <div className="ops-alert success" role="status"><Check size={15} />{success}</div>}
          <section className="sessions-section"><div className="section-heading"><div><span>SCHEDULE</span><h3>Academy Sessions</h3></div><button type="button" className="primary-button compact" onClick={() => { setShowCreate(true); setSuccess('') }}><Plus size={15} /> Create Session</button></div>
            {showCreate && <CreateSessionForm cohort={cohort} onCreated={handleCreated} onCancel={() => setShowCreate(false)} />}
            {isLoading ? <div className="ops-loading" role="status">Loading sessions...</div> : sessions.length === 0 ? <div className="ops-empty"><CalendarDays size={24} /><h4>No sessions scheduled</h4><p>Create the first Academy session for this cohort.</p></div> : <div className="session-list">{sessions.map((item) => <button type="button" className="session-card" key={item.id} onClick={() => setSelectedSessionId(item.id)}><div className="session-date-block"><strong>{new Date(`${item.session_date}T00:00:00`).getDate()}</strong><span>{new Date(`${item.session_date}T00:00:00`).toLocaleString('en', { month: 'short' })}</span></div><div><strong>{item.title}</strong><span>{formatTime(item.start_time)}–{formatTime(item.end_time)}</span></div><StatusBadge status={item.status} /><ChevronRight size={17} /></button>)}</div>}
          </section>
        </div>
      </aside>
      {selectedSession && <SessionDetail session={selectedSession} cohort={cohort} onClose={() => setSelectedSessionId(null)} onSessionUpdated={(updated) => setSessions((current) => current.map((item) => item.id === updated.id ? updated : item))} />}
    </div>
  )
}

function CohortsPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [cohorts, setCohorts] = useState([])
  const [summaries, setSummaries] = useState({})
  const [selectedCohortId, setSelectedCohortId] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [showCreate, setShowCreate] = useState(false)

  useEffect(() => {
    if (searchParams.get('action') !== 'create') return
    setShowCreate(true)
    setSuccess('')
    const next = new URLSearchParams(searchParams)
    next.delete('action')
    setSearchParams(next, { replace: true })
  }, [searchParams, setSearchParams])

  useEffect(() => {
    let current = true
    getCohorts().then((data) => {
      if (!current) return
      setCohorts(data)
      getCohortSummaries()
        .then((items) => { if (current) setSummaries(Object.fromEntries(items.map((item) => [item.cohort_id, item]))) })
        .catch(() => {})
    }).catch((requestError) => { if (current) setError(requestError.message || 'Unable to load cohorts.') }).finally(() => { if (current) setIsLoading(false) })
    return () => { current = false }
  }, [])

  const selectedCohort = useMemo(() => cohorts.find((item) => item.id === selectedCohortId), [cohorts, selectedCohortId])

  async function refreshSummary(cohortId) {
    try {
      const summary = await getCohortSummary(cohortId)
      setSummaries((current) => ({ ...current, [cohortId]: summary }))
    } catch {
      // Cohort management remains usable if summary refresh fails.
    }
  }

  function handleCreated(created) {
    setCohorts((current) => [created, ...current])
    setShowCreate(false)
    setSuccess('Cohort created successfully.')
    setError('')
    refreshSummary(created.id)
  }

  function handleUpdated(updated) {
    setCohorts((current) => current.map((item) => item.id === updated.id ? updated : item))
    refreshSummary(updated.id)
  }

  return (
    <div className="cohorts-page">
      <header className="cohorts-page-header"><div><span className="page-kicker">ACADEMY OPERATIONS</span><h2>Cohorts</h2><p>Create cohorts, monitor enrollment, and continue into sessions and attendance.</p></div><button type="button" className="primary-button header-action" onClick={() => { setShowCreate(true); setSuccess('') }}><Plus size={16} /> Create Cohort</button></header>
      {error && <div className="ops-alert error" role="alert">{error}</div>}
      {success && <div className="ops-alert success" role="status"><Check size={15} />{success}</div>}
      <section className="cohorts-panel" aria-busy={isLoading}>
        <div className="cohorts-panel-heading"><div><h3>All Cohorts</h3><span>{isLoading ? 'Loading...' : `${cohorts.length} ${cohorts.length === 1 ? 'cohort' : 'cohorts'}`}</span></div></div>
        {isLoading ? <div className="cohorts-loading" role="status">{[1, 2, 3].map((item) => <span key={item} />)}</div> : cohorts.length === 0 ? <div className="ops-empty large"><Users size={28} /><h3>No cohorts yet</h3><p>Create the first cohort to begin scheduling Academy sessions.</p><button type="button" className="primary-button empty-action" onClick={() => setShowCreate(true)}>Create your first cohort</button></div> : <div className="cohort-grid">{cohorts.map((cohort) => { const summary = summaries[cohort.id]; return <article className="cohort-card" key={cohort.id}><div className="cohort-card-top"><span className="cohort-icon"><Users size={19} /></span><span>{cohort.city}</span></div><h3>{cohort.name}</h3><div className="cohort-date-range"><CalendarDays size={15} /><span>{formatDate(cohort.start_date)} – {formatDate(cohort.end_date)}</span></div><div className="cohort-usage"><Users size={15} /><span>{summary ? (cohort.capacity == null ? `${summary.enrollment_count} enrolled · No capacity limit` : `${summary.enrollment_count} / ${cohort.capacity} enrolled`) : (cohort.capacity == null ? 'No capacity limit' : `Capacity ${cohort.capacity}`)}</span></div><div className="cohort-card-footer"><span>{summary ? `${summary.active_enrollment_count} active` : 'Enrollment loading...'}</span><button type="button" onClick={() => setSelectedCohortId(cohort.id)}>Open Cohort <ChevronRight size={16} /></button></div></article> })}</div>}
      </section>
      {showCreate && <div className="ops-panel-backdrop" onMouseDown={(event) => event.target === event.currentTarget && setShowCreate(false)}><aside className="ops-detail-panel cohort-create-panel" role="dialog" aria-modal="true" aria-labelledby="create-cohort-title"><header className="ops-panel-header"><span>COHORT MANAGEMENT</span><button type="button" className="close-button" onClick={() => setShowCreate(false)} aria-label="Close create cohort form"><X size={19} /></button></header><div className="ops-panel-content"><span className="page-kicker">NEW COHORT</span><h2 id="create-cohort-title">Create Cohort</h2><p className="form-intro">Add the basic cohort information now. Sessions can be scheduled after creation.</p><CohortForm onSaved={handleCreated} onCancel={() => setShowCreate(false)} /></div></aside></div>}
      {selectedCohort && <CohortDetail cohort={selectedCohort} summary={summaries[selectedCohort.id]} onUpdated={handleUpdated} onClose={() => setSelectedCohortId(null)} />}
    </div>
  )
}

export default CohortsPage
