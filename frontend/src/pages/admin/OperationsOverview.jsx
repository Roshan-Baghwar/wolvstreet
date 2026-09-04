import { useCallback, useEffect, useState } from 'react'
import { AlertCircle, ArrowRight, CalendarX2 } from 'lucide-react'
import { Link } from 'react-router-dom'
import { getOperationsSummary } from '../../api/operations'
import { ATTENDANCE_STATE_LABELS, TIMING_LABELS, formatAcademyDate, formatAcademyTime } from '../../components/Operations/operationsFormat'
import './Operations.css'

function SessionList({ title, kicker, items, empty, attendanceAction = false }) {
  return <section className="operations-section"><header className="operations-section-header"><div><span className="operations-kicker">{kicker}</span><h2>{title}</h2></div><Link to="/admin/sessions">View all sessions</Link></header>
    {items.length === 0 ? <div className="operations-empty"><CalendarX2 size={25} /><h3>{empty}</h3></div> : <div className="operations-session-list">{items.map((session) => <Link className="operations-session-card" to={`/admin/sessions/${session.id}`} key={session.id}>
      <div className="operations-session-identity"><strong>{session.title}</strong><span>{formatAcademyDate(session.session_date)} · {formatAcademyTime(session.start_time)}–{formatAcademyTime(session.end_time)}</span></div>
      <div className="operations-session-context"><strong>{session.cohort_name}</strong><span>{session.cohort_city}</span></div>
      <span className={`ops-status timing-${session.timing_state}`}>{TIMING_LABELS[session.timing_state]}</span>
      <div className="operations-attendance"><strong>{session.recorded_attendance_count} / {session.expected_roster_count}</strong><span>{ATTENDANCE_STATE_LABELS[session.attendance_state]}</span></div>
      <strong>{attendanceAction ? 'Open Attendance' : 'Open Session'} <ArrowRight size={14} aria-hidden="true" /></strong>
    </Link>)}</div>}
  </section>
}

export default function OperationsOverview() {
  const [data, setData] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const load = useCallback(async () => { setIsLoading(true); setError(''); try { setData(await getOperationsSummary()) } catch (requestError) { setError(requestError.message || 'Unable to load Academy operations.') } finally { setIsLoading(false) } }, [])
  useEffect(() => { load() }, [load])
  if (isLoading) return <div className="operations-state" role="status">Loading Academy operations...</div>
  if (error) return <div className="operations-state operations-error" role="alert"><AlertCircle size={28} /><h2>Operations unavailable</h2><p>{error}</p><button className="operations-retry" type="button" onClick={load}>Retry</button></div>
  const metrics = [['Sessions Today', data.counts.sessions_today], ['Remaining Today', data.counts.remaining_today], ['In Progress', data.counts.in_progress], ['Attendance Due', data.counts.attendance_due], ['Attendance Complete', data.counts.attendance_complete_today], ['Date-active Cohorts', data.counts.active_cohorts_today]]
  return <div className="operations-page"><header className="operations-header"><div><span className="operations-kicker">ACADEMY OPERATIONS</span><h1>What needs attention today?</h1><p>Run sessions and complete attendance from one place.</p></div><time dateTime={data.as_of}>As of {new Intl.DateTimeFormat('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' }).format(new Date(data.as_of))} IST</time></header>
    <section className="operations-summary-grid" aria-label="Operations summary">{metrics.map(([label, value]) => <article className="operations-summary-card" key={label}><span>{label}</span><strong>{value}</strong></article>)}</section>
    <SessionList title="In Progress" kicker="RUNNING NOW" items={data.in_progress_sessions} empty="No sessions currently in progress" />
    <SessionList title="Attendance Due" kicker="NEEDS ATTENTION" items={data.attendance_due_sessions} empty="No attendance needs attention" attendanceAction />
    <SessionList title="Today's Schedule" kicker="TODAY" items={data.today_sessions} empty="No sessions today" />
    <SessionList title="Upcoming Sessions" kicker="NEXT 7 DAYS" items={data.upcoming_sessions} empty="No upcoming sessions" />
  </div>
}
