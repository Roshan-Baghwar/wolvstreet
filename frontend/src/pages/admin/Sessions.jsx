import { useCallback, useEffect, useRef, useState } from 'react'
import { AlertCircle, CalendarX2 } from 'lucide-react'
import { Link } from 'react-router-dom'
import { getCohorts } from '../../api/cohorts'
import { getOperationsSessions } from '../../api/operations'
import { ATTENDANCE_STATE_LABELS, SESSION_STATUS_LABELS, TIMING_LABELS, formatAcademyDate, formatAcademyTime } from '../../components/Operations/operationsFormat'
import './Operations.css'

const EMPTY_FILTERS = { search: '', cohort_id: '', status: '', attendance_state: '', date_from: '', date_to: '' }
const PAGE_SIZE = 25

function SessionCard({ session }) {
  return <Link className="operations-session-card" to={`/admin/sessions/${session.id}`}><div className="operations-session-identity"><strong>{session.title}</strong><span>{session.cohort_name} · {session.cohort_city}</span></div><span className={`ops-status ${session.status}`}>{SESSION_STATUS_LABELS[session.status]}</span><div className="operations-session-context"><strong>{formatAcademyDate(session.session_date)}</strong><span>{formatAcademyTime(session.start_time)}–{formatAcademyTime(session.end_time)}</span></div><span className={`ops-status timing-${session.timing_state}`}>{TIMING_LABELS[session.timing_state]}</span><div className="operations-attendance"><strong>{session.recorded_attendance_count} / {session.expected_roster_count}</strong><span>{ATTENDANCE_STATE_LABELS[session.attendance_state]}</span></div><strong>Open Session</strong></Link>
}

export default function Sessions() {
  const request = useRef(0)
  const [draft, setDraft] = useState(EMPTY_FILTERS)
  const [filters, setFilters] = useState(EMPTY_FILTERS)
  const [offset, setOffset] = useState(0)
  const [page, setPage] = useState(null)
  const [cohorts, setCohorts] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [cohortError, setCohortError] = useState('')
  const load = useCallback(async () => { const id = ++request.current; setIsLoading(true); setError(''); try { const data = await getOperationsSessions({ ...filters, limit: PAGE_SIZE, offset }); if (id === request.current) setPage(data) } catch (requestError) { if (id === request.current) setError(requestError.message || 'Unable to load sessions.') } finally { if (id === request.current) setIsLoading(false) } }, [filters, offset])
  useEffect(() => { const sequence = request; load(); return () => { sequence.current++ } }, [load])
  useEffect(() => { getCohorts().then(setCohorts).catch(() => setCohortError('Cohort filters are unavailable. You can still use the other filters.')) }, [])
  function submit(event) { event.preventDefault(); setOffset(0); setFilters(draft) }
  function reset() { setDraft(EMPTY_FILTERS); setFilters(EMPTY_FILTERS); setOffset(0) }
  const filtered = Object.values(filters).some(Boolean)
  return <div className="operations-page"><header className="operations-header"><div><span className="operations-kicker">ACADEMY OPERATIONS</span><h1>Sessions</h1><p>Find sessions, review timing, and open attendance.</p></div><Link className="admin-button admin-button--secondary" to="/admin/cohorts">Create Session</Link></header>
    {cohortError && <p role="alert">{cohortError}</p>}
    <section className="operations-filter-panel"><form className="operations-filters" onSubmit={submit}>
      <label><span>Search</span><input value={draft.search} onChange={(event) => setDraft({ ...draft, search: event.target.value })} placeholder="Session or cohort" /></label>
      <label><span>Cohort</span><select value={draft.cohort_id} onChange={(event) => setDraft({ ...draft, cohort_id: event.target.value })}><option value="">All cohorts</option>{cohorts.map((cohort) => <option value={cohort.id} key={cohort.id}>{cohort.name}</option>)}</select></label>
      <label><span>Session Status</span><select value={draft.status} onChange={(event) => setDraft({ ...draft, status: event.target.value })}><option value="">All statuses</option>{Object.entries(SESSION_STATUS_LABELS).map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select></label>
      <label><span>Attendance State</span><select value={draft.attendance_state} onChange={(event) => setDraft({ ...draft, attendance_state: event.target.value })}><option value="">All states</option>{Object.entries(ATTENDANCE_STATE_LABELS).map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select></label>
      <label><span>Date From</span><input type="date" value={draft.date_from} onChange={(event) => setDraft({ ...draft, date_from: event.target.value })} /></label>
      <label><span>Date To</span><input type="date" value={draft.date_to} onChange={(event) => setDraft({ ...draft, date_to: event.target.value })} /></label>
    </form><div className="operations-filter-actions"><button type="button" onClick={() => { setOffset(0); setFilters(draft) }}>Apply Filters</button><button type="button" onClick={reset}>Reset</button></div></section>
    {isLoading ? <div className="operations-state" role="status">Loading sessions...</div> : error ? <div className="operations-state operations-error" role="alert"><AlertCircle size={26} /><h2>Sessions unavailable</h2><p>{error}</p><button className="operations-retry" type="button" onClick={load}>Retry</button></div> : page.items.length === 0 ? <div className="operations-state"><CalendarX2 size={28} /><h2>{filtered ? 'No sessions match these filters' : 'No sessions yet'}</h2><p>{filtered ? 'Reset or adjust the filters to see more sessions.' : 'Create sessions from a cohort schedule.'}</p></div> : <>
      <div className="sessions-table-wrap"><table className="sessions-table"><thead><tr><th scope="col">Session</th><th scope="col">Cohort</th><th scope="col">Date</th><th scope="col">Time</th><th scope="col">Session Status</th><th scope="col">Timing</th><th scope="col">Attendance</th><th scope="col">Action</th></tr></thead><tbody>{page.items.map((session) => <tr key={session.id}><td><div className="session-cell"><strong>{session.title}</strong>{session.notes && <span>{session.notes}</span>}</div></td><td><div className="session-cell"><strong>{session.cohort_name}</strong><span>{session.cohort_city}</span></div></td><td>{formatAcademyDate(session.session_date)}</td><td>{formatAcademyTime(session.start_time)}–{formatAcademyTime(session.end_time)}</td><td><span className={`ops-status ${session.status}`}>{SESSION_STATUS_LABELS[session.status]}</span></td><td><span className={`ops-status timing-${session.timing_state}`}>{TIMING_LABELS[session.timing_state]}</span></td><td><div className="operations-attendance"><strong>{session.recorded_attendance_count} / {session.expected_roster_count}</strong><span>{ATTENDANCE_STATE_LABELS[session.attendance_state]}</span></div></td><td><Link className="session-open-link" to={`/admin/sessions/${session.id}`}>Open Session</Link></td></tr>)}</tbody></table></div>
      <div className="sessions-mobile">{page.items.map((session) => <SessionCard session={session} key={session.id} />)}</div>
      <nav className="operations-pagination" aria-label="Sessions pagination"><span>Showing {page.offset + 1}–{Math.min(page.offset + page.items.length, page.total)} of {page.total}</span><div><button type="button" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}>Previous</button><button type="button" disabled={offset + PAGE_SIZE >= page.total} onClick={() => setOffset(offset + PAGE_SIZE)}>Next</button></div></nav>
    </>}
  </div>
}
