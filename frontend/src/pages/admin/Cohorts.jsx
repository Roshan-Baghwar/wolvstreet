import Modal from '../../components/Modal'
import { useEffect, useMemo, useState } from 'react'
import { CalendarDays, Check, ChevronRight, MapPin, Plus, Users, X } from 'lucide-react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { createCohort, getCohorts, getCohortSummaries, getCohortSummary, updateCohort } from '../../api/cohorts'
import { createCohortSession, getCohortSessions } from '../../api/academyOperations'
import './Cohorts.css'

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

function StatusBadge({ status }) {
  return <span className={`ops-status session-${status}`}>{SESSION_STATUS_LABELS[status]}</span>
}

function CohortForm({ cohort, onSaved, onCancel, onBusy }) {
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
    onBusy(true)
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
      onBusy(false)
      setIsSaving(false)
    }
  }

  return (
    <form className="cohort-management-form" onSubmit={handleSubmit}>
      {isEditing && <p className="form-wide">Changing dates changes evaluation milestones and completion timing for enrolled students. Dates are locked once evaluation participation exists.</p>}
      {error && <div className="ops-alert error form-wide" role="alert">{error}</div>}
      <label className="form-wide"><span>Cohort Name</span><input name="name" value={form.name} onChange={updateField} disabled={isSaving} required placeholder="e.g. Ranchi — Sep 2026" autoFocus /></label>
      <label><span>City</span><input name="city" value={form.city} onChange={updateField} disabled={isSaving} required placeholder="e.g. Ranchi" /></label>
      <label><span>Planned capacity <small>Optional</small></span><input type="number" name="capacity" min="1" step="1" value={form.capacity} onChange={updateField} disabled={isSaving} placeholder="Not specified" /></label>
      <label><span>Start Date</span><input type="date" name="start_date" value={form.start_date} onChange={updateField} disabled={isSaving} required /></label>
      <label><span>End Date</span><input type="date" name="end_date" min={form.start_date} value={form.end_date} onChange={updateField} disabled={isSaving} required /></label>
      <div className="form-actions form-wide"><button type="button" className="secondary-button" onClick={onCancel} disabled={isSaving}>Cancel</button><button type="submit" className="primary-button" disabled={isSaving}>{isSaving ? (isEditing ? 'Saving...' : 'Creating...') : (isEditing ? 'Save Changes' : 'Create Cohort')}</button></div>
    </form>
  )
}

function CreateSessionForm({ cohort, onCreated, onCancel, onBusy }) {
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
    if (isCreating) return
    onBusy(true)
    setIsCreating(true)
    try {
      const created = await createCohortSession(cohort.id, {
        ...form, title: form.title.trim(), notes: form.notes.trim() || null,
      })
      onCreated(created)
    } catch (requestError) {
      setError(requestError.message || 'Unable to create this session.')
    } finally {
      onBusy(false)
      setIsCreating(false)
    }
  }

  return (
    <form className="session-create-form" onSubmit={handleSubmit}>
      <div className="section-heading"><div><span>NEW SESSION</span><h3>Create Session</h3></div><button type="button" onClick={onCancel} disabled={isCreating} aria-label="Close form"><X size={18} /></button></div>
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

function CohortDetail({ cohort, summary, onClose, onUpdated }) {
  const navigate = useNavigate()
  const [retry, setRetry] = useState(0)
  const [sessions, setSessions] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [busy, setBusy] = useState(false)
  const [showCreate, setShowCreate] = useState(false)
  const [showEdit, setShowEdit] = useState(false)

  useEffect(() => {
    let current = true
    setIsLoading(true); setError('')
    getCohortSessions(cohort.id).then((data) => { if (current) setSessions(data) }).catch((requestError) => { if (current) setError(requestError.message || 'Unable to load cohort sessions.') }).finally(() => { if (current) setIsLoading(false) })
    return () => { current = false }
  }, [cohort.id, retry])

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
    <Modal onClose={onClose} busy={busy} aria-labelledby="cohort-title"><div className="ops-panel-backdrop" onMouseDown={(event) => event.target === event.currentTarget && !busy && onClose()}>
      <aside className="ops-detail-panel" aria-labelledby="cohort-title">
        <header className="ops-panel-header"><span>COHORT DETAILS</span><button type="button" className="close-button" onClick={onClose} disabled={busy} aria-label="Close cohort"><X size={19} /></button></header>
        <div className="ops-panel-content">
          <div className="cohort-detail-title"><div><h2 id="cohort-title">{cohort.name}</h2><p><MapPin size={15} />{cohort.city}</p></div><button type="button" className="secondary-button" disabled={busy || showCreate} onClick={() => { setShowEdit(true); setSuccess('') }}>Edit Cohort</button></div>
          {showEdit && <CohortForm onBusy={setBusy} cohort={cohort} onSaved={handleUpdated} onCancel={() => setShowEdit(false)} />}
          <dl className="cohort-facts"><div><dt>Starts</dt><dd>{formatDate(cohort.start_date)}</dd></div><div><dt>Ends</dt><dd>{formatDate(cohort.end_date)}</dd></div><div><dt>Enrollment</dt><dd>{summary ? (cohort.capacity == null ? `${summary.enrollment_count} enrolled` : `${summary.enrollment_count} / ${cohort.capacity}`) : 'Unavailable'}</dd></div><div><dt>Active</dt><dd>{summary ? summary.active_enrollment_count : '—'}</dd></div></dl>
          {error && <div className="ops-alert error" role="alert">{error} <button type="button" onClick={() => setRetry(n => n + 1)}>Retry</button></div>}
          {success && <div className="ops-alert success" role="status"><Check size={15} />{success}</div>}
          <section className="sessions-section"><div className="section-heading"><div><span>SCHEDULE</span><h3>Academy Sessions</h3></div><button type="button" className="primary-button compact" disabled={busy || showEdit} onClick={() => { setShowCreate(true); setSuccess('') }}><Plus size={15} /> Create Session</button></div>
            {showCreate && <CreateSessionForm onBusy={setBusy} cohort={cohort} onCreated={handleCreated} onCancel={() => setShowCreate(false)} />}
            {isLoading ? <div className="ops-loading" role="status">Loading sessions...</div> : error ? null : sessions.length === 0 ? <div className="ops-empty"><CalendarDays size={24} /><h4>No sessions scheduled</h4><p>Create the first Academy session for this cohort.</p></div> : <div className="session-list">{sessions.map((item) => <button type="button" className="session-card" disabled={busy} key={item.id} onClick={() => navigate(`/admin/sessions/${item.id}`)}><div className="session-date-block"><strong>{new Date(`${item.session_date}T00:00:00`).getDate()}</strong><span>{new Date(`${item.session_date}T00:00:00`).toLocaleString('en', { month: 'short' })}</span></div><div><strong>{item.title}</strong><span>{formatTime(item.start_time)}–{formatTime(item.end_time)}</span></div><StatusBadge status={item.status} /><ChevronRight size={17} /></button>)}</div>}
          </section>
        </div>
      </aside>
    </div></Modal>
  )
}

function CohortsPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [retry, setRetry] = useState(0)
  const [cohorts, setCohorts] = useState([])
  const [summaries, setSummaries] = useState({})
  const [selectedCohortId, setSelectedCohortId] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [busy, setBusy] = useState(false)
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
    setIsLoading(true); setError('')
    getCohorts().then((data) => {
      if (!current) return
      setCohorts(data)
      getCohortSummaries()
        .then((items) => { if (current) setSummaries(Object.fromEntries(items.map((item) => [item.cohort_id, item]))) })
        .catch(() => {})
    }).catch((requestError) => { if (current) setError(requestError.message || 'Unable to load cohorts.') }).finally(() => { if (current) setIsLoading(false) })
    return () => { current = false }
  }, [retry])

  const selectedCohort = useMemo(() => cohorts.find((item) => item.id === selectedCohortId), [cohorts, selectedCohortId])

  async function refreshSummary(cohortId) {
    try {
      const summary = await getCohortSummary(cohortId)
      setSummaries((current) => ({ ...current, [cohortId]: summary }))
    } catch {
      setSummaries((current) => { const next = { ...current }; delete next[cohortId]; return next })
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
    <div className="cohorts-page admin-page core-page">
      <header className="cohorts-page-header admin-page-header"><div><span className="page-kicker admin-page-kicker">ACADEMY OPERATIONS</span><h2 className="admin-page-title">Cohorts</h2><p className="admin-page-description">Create cohorts and schedule sessions. Capacity is informational and does not block enrollment.</p></div><button type="button" className="primary-button header-action admin-button" onClick={() => { setShowCreate(true); setSuccess('') }}><Plus size={16} /> Create Cohort</button></header>
      {error && <div className="ops-alert error" role="alert">{error} <button type="button" onClick={() => setRetry(n => n + 1)}>Retry</button></div>}
      {success && <div className="ops-alert success" role="status"><Check size={15} />{success}</div>}
      <section className="cohorts-panel admin-data-surface" aria-busy={isLoading}>
        <div className="cohorts-panel-heading"><div><h3>All Cohorts</h3><span>{isLoading ? 'Loading...' : `${cohorts.length} ${cohorts.length === 1 ? 'cohort' : 'cohorts'}`}</span></div></div>
        {isLoading ? <div className="cohorts-loading" role="status">{[1, 2, 3].map((item) => <span key={item} />)}</div> : error ? null : cohorts.length === 0 ? <div className="ops-empty large"><Users size={28} /><h3>No cohorts yet</h3><p>Create the first cohort to begin scheduling Academy sessions.</p><button type="button" className="primary-button empty-action" onClick={() => setShowCreate(true)}>Create your first cohort</button></div> : <div className="cohort-grid">{cohorts.map((cohort) => { const summary = summaries[cohort.id]; return <article className="cohort-card" key={cohort.id}><div className="cohort-card-top"><span className="cohort-icon"><Users size={19} /></span><span>{cohort.city}</span></div><h3>{cohort.name}</h3><div className="cohort-date-range"><CalendarDays size={15} /><span>{formatDate(cohort.start_date)} – {formatDate(cohort.end_date)}</span></div><div className="cohort-usage"><Users size={15} /><span>{summary ? (cohort.capacity == null ? `${summary.enrollment_count} enrolled · Planned capacity not specified` : `${summary.enrollment_count} enrolled · Planned capacity ${cohort.capacity}`) : (cohort.capacity == null ? 'Planned capacity not specified' : `Planned capacity ${cohort.capacity}`)}</span></div><div className="cohort-card-footer"><span>{summary ? `${summary.active_enrollment_count} active` : 'Enrollment summary unavailable'}</span><button type="button" onClick={() => setSelectedCohortId(cohort.id)}>Open Cohort <ChevronRight size={16} /></button></div></article> })}</div>}
      </section>
      {showCreate && <Modal onClose={() => setShowCreate(false)} busy={busy} aria-labelledby="create-cohort-title"><div className="ops-panel-backdrop" onMouseDown={(event) => event.target === event.currentTarget && !busy && setShowCreate(false)}><aside className="ops-detail-panel cohort-create-panel" aria-labelledby="create-cohort-title"><header className="ops-panel-header"><span>COHORT MANAGEMENT</span><button type="button" className="close-button" onClick={() => setShowCreate(false)} disabled={busy} aria-label="Close create cohort form"><X size={19} /></button></header><div className="ops-panel-content"><span className="page-kicker">NEW COHORT</span><h2 id="create-cohort-title">Create Cohort</h2><p className="form-intro">Add the basic cohort information now. Sessions can be scheduled after creation.</p><CohortForm onBusy={setBusy} onSaved={handleCreated} onCancel={() => setShowCreate(false)} /></div></aside></div></Modal>}
      {selectedCohort && <CohortDetail cohort={selectedCohort} summary={summaries[selectedCohort.id]} onUpdated={handleUpdated} onClose={() => setSelectedCohortId(null)} />}
    </div>
  )
}

export default CohortsPage
