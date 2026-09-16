import { useEffect, useState } from 'react'
import { ArrowLeft, CalendarDays, Mail, Phone, UserRound } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { getStudent } from '../../api/students'
import StudentEnrollmentWorkspace from '../../components/Students/StudentEnrollmentWorkspace'
import StudentAttendancePanel from '../../components/Students/StudentAttendancePanel'
import './StudentDetails.css'

function formatDate(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '--'
  return new Intl.DateTimeFormat('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }).format(date)
}

export default function StudentDetails() {
  const { studentId } = useParams()
  const [student, setStudent] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [notFound, setNotFound] = useState(false)
  const [activeSection, setActiveSection] = useState('enrollments')

  useEffect(() => {
    let current = true
    getStudent(studentId).then((data) => { if (current) setStudent(data) }).catch((requestError) => {
      if (!current) return
      if (requestError.status === 404) setNotFound(true)
      else setError(requestError.message || 'Unable to load this student.')
    }).finally(() => { if (current) setIsLoading(false) })
    return () => { current = false }
  }, [studentId])

  if (isLoading) return <div className="student-details-state" role="status">Loading student profile...</div>
  if (notFound) return <div className="student-details-state"><UserRound size={30} /><h2>Student not found</h2><p>This student may no longer be available.</p><Link to="/admin/students"><ArrowLeft size={15} /> Back to Students</Link></div>
  if (error || !student) return <div className="student-details-state"><UserRound size={30} /><h2>Student profile unavailable</h2><p>{error}</p><Link to="/admin/students"><ArrowLeft size={15} /> Back to Students</Link></div>

  return <div className="student-details-page">
    <Link className="student-details-back" to="/admin/students"><ArrowLeft size={16} /> Back to Students</Link>
    <header className="student-details-hero" aria-labelledby="student-details-title">
      <span className="student-details-avatar">{student.full_name.charAt(0).toUpperCase()}</span>
      <div><span className="student-details-kicker">STUDENT CONTEXT</span><h1 id="student-details-title">{student.full_name}</h1><div className="student-details-contact"><a href={`mailto:${student.email}`}><Mail size={14} />{student.email}</a><a href={`tel:${student.phone}`}><Phone size={14} />{student.phone}</a><span><CalendarDays size={14} />Joined {formatDate(student.created_at)}</span></div></div>
    </header>
    <nav className="student-details-tabs" aria-label="Student sections">
      <button type="button" aria-pressed={activeSection === 'enrollments'} className={activeSection === 'enrollments' ? 'active' : ''} onClick={() => setActiveSection('enrollments')}>Overview & Enrollments</button>
      <button type="button" aria-pressed={activeSection === 'attendance'} className={activeSection === 'attendance' ? 'active' : ''} onClick={() => setActiveSection('attendance')}>Attendance</button>
    </nav>
    {activeSection === 'enrollments' ? <StudentEnrollmentWorkspace student={student} /> : <StudentAttendancePanel studentId={student.id} />}
  </div>
}
