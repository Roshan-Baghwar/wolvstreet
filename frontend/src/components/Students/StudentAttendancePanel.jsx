import { useEffect, useState } from 'react'
import { CalendarCheck, Clock3 } from 'lucide-react'
import { getStudentAttendance } from '../../api/academyOperations'
import './StudentAttendancePanel.css'

const LABELS = { present: 'Present', late: 'Late', absent: 'Absent', excused: 'Excused' }
function formatDate(value) { return new Intl.DateTimeFormat('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }).format(new Date(`${value}T00:00:00`)) }
function formatDateTime(value) { return value ? new Intl.DateTimeFormat('en-GB', { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }).format(new Date(value)) : '—' }
function formatTime(value) { const [hour, minute] = value.split(':').map(Number); return new Intl.DateTimeFormat('en-IN', { hour: 'numeric', minute: '2-digit', hour12: true }).format(new Date(2000, 0, 1, hour, minute)) }
function Badge({ status }) { return <span className={`student-attendance-badge ${status}`}>{LABELS[status] || status}</span> }

export default function StudentAttendancePanel({ studentId }) {
  const [data, setData] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  useEffect(() => {
    let current = true
    getStudentAttendance(studentId).then((response) => { if (current) setData(response) }).catch((requestError) => { if (current) setError(requestError.message || 'Unable to load attendance history.') }).finally(() => { if (current) setIsLoading(false) })
    return () => { current = false }
  }, [studentId])
  if (isLoading) return <div className="student-attendance-state" role="status">Loading attendance history...</div>
  if (error) return <div className="student-attendance-state error" role="alert"><h2>Attendance unavailable</h2><p>{error}</p></div>
  const { summary, records } = data
  const cards = [['Attendance Rate', `${summary.attendance_percentage.toFixed(2)}%`, 'rate'], ['Present', summary.present, 'present'], ['Late', summary.late, 'late'], ['Absent', summary.absent, 'absent'], ['Excused', summary.excused, 'excused']]
  return <section className="student-attendance-panel">
    <header className="student-attendance-heading"><div><span>ACADEMY HISTORY</span><h2>Attendance</h2><p>Recorded attendance across all Academy enrollments.</p></div><strong>{summary.total_recorded} recorded</strong></header>
    <div className="student-attendance-summary" aria-label="Attendance summary">{cards.map(([label, value, type]) => <article className={type} key={label}><span>{label}</span><strong>{value}</strong></article>)}</div>
    {records.length === 0 ? <div className="student-attendance-empty"><CalendarCheck size={28} /><h3>No attendance recorded</h3><p>No attendance has been recorded for this student yet.</p></div> : <>
      <div className="student-attendance-table-wrap"><table className="student-attendance-table"><thead><tr><th>Session</th><th>Cohort</th><th>Date</th><th>Time</th><th>Status</th><th>Check-in</th></tr></thead><tbody>{records.map((record) => <tr key={record.attendance_id}><td><strong>{record.session_title}</strong>{record.notes && <span>{record.notes}</span>}</td><td>{record.cohort_name}</td><td>{formatDate(record.session_date)}</td><td>{formatTime(record.start_time)}–{formatTime(record.end_time)}</td><td><Badge status={record.status} /></td><td>{formatDateTime(record.checked_in_at)}</td></tr>)}</tbody></table></div>
      <div className="student-attendance-mobile">{records.map((record) => <article key={record.attendance_id}><header><div><strong>{record.session_title}</strong><span>{record.cohort_name}</span></div><Badge status={record.status} /></header><div className="attendance-mobile-facts"><span><CalendarCheck size={14} />{formatDate(record.session_date)}</span><span><Clock3 size={14} />{formatTime(record.start_time)}–{formatTime(record.end_time)}</span></div><dl><div><dt>Check-in</dt><dd>{formatDateTime(record.checked_in_at)}</dd></div></dl>{record.notes && <p>{record.notes}</p>}</article>)}</div>
    </>}
  </section>
}
