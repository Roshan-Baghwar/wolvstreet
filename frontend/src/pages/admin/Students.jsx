import Modal from '../../components/Modal'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ChevronRight, Eye, Plus, Search, UserPlus, Users, X } from 'lucide-react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { getStudentEnrollments } from '../../api/enrollments'
import { createStudent, getStudents } from '../../api/students'
import './Students.css'

function getInitials(name) {
  const words = name.trim().split(/\s+/).filter(Boolean)
  return words.slice(0, 2).map((word) => word.charAt(0)).join('').toUpperCase() || 'S'
}

function formatJoinedDate(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '--'

  return new Intl.DateTimeFormat('en-GB', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  }).format(date)
}

function StudentDrawer({ student, onClose }) {
  const [enrollments, setEnrollments] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const closeButtonRef = useRef(null)
  const navigate = useNavigate()

  useEffect(() => {
    closeButtonRef.current?.focus()
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => { document.body.style.overflow = previousOverflow }
  }, [])

  useEffect(() => {
    let isCurrent = true
    getStudentEnrollments(student.id).then((enrollmentData) => {
      if (isCurrent) setEnrollments(enrollmentData)
    }).catch((requestError) => {
        if (isCurrent) setLoadError(requestError.message || 'Unable to load enrollment information.')
      }).finally(() => {
        if (isCurrent) setIsLoading(false)
      })
    return () => { isCurrent = false }
  }, [student.id])

  useEffect(() => {
    function handleKeyDown(event) {
      if (event.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [onClose])

  const activeCount = enrollments.filter((enrollment) => enrollment.status === 'active').length

  return (
    <Modal onClose={onClose} aria-labelledby="student-drawer-title"><div className="student-drawer-backdrop" onMouseDown={(event) => {
      if (event.target === event.currentTarget) onClose()
    }}>
      <aside className="student-drawer" aria-labelledby="student-drawer-title">
        <header className="student-drawer-header">
          <div><span>STUDENT DETAILS</span><h2 id="student-drawer-title">{student.full_name}</h2></div>
          <button ref={closeButtonRef} type="button" aria-label="Close student details" onClick={onClose}>
            <X size={19} strokeWidth={1.8} />
          </button>
        </header>

        <div className="student-drawer-content">
          <dl className="student-profile-fields">
            <div><dt>Full Name</dt><dd>{student.full_name}</dd></div>
            <div><dt>Email</dt><dd><a href={`mailto:${student.email}`}>{student.email}</a></dd></div>
            <div><dt>Phone</dt><dd><a href={`tel:${student.phone}`}>{student.phone}</a></dd></div>
            <div><dt>Joined</dt><dd>{formatJoinedDate(student.created_at)}</dd></div>
          </dl>

          <section className="student-quick-academy">
            <span>ACADEMY</span><h3>Enrollment summary</h3>
            {loadError && <div className="student-drawer-alert student-drawer-error" role="alert">{loadError}</div>}
            {isLoading ? (
              <p className="student-quick-loading" role="status">Loading enrollment summary...</p>
            ) : !loadError && <div className="student-quick-summary"><div><strong>{enrollments.length}</strong><span>Total {enrollments.length === 1 ? 'enrollment' : 'enrollments'}</span></div><div><strong>{activeCount}</strong><span>Active</span></div></div>}
          </section>
          <button type="button" className="manage-student-button" onClick={() => { onClose(); navigate(`/admin/students/${student.id}`) }}>Manage Student <ChevronRight size={16} /></button>
        </div>
      </aside>
    </div></Modal>
  )
}

function StudentDialog({ onClose, onCreated }) {
  const [form, setForm] = useState({ full_name: '', email: '', phone: '' })
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [error, setError] = useState('')
  const nameInputRef = useRef(null)

  useEffect(() => {
    nameInputRef.current?.focus()
  }, [])

  useEffect(() => {
    function handleKeyDown(event) {
      if (event.key === 'Escape' && !isSubmitting) onClose()
    }

    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [isSubmitting, onClose])

  function updateField(event) {
    const { name, value } = event.target
    setForm((current) => ({ ...current, [name]: value }))
  }

  async function handleSubmit(event) {
    event.preventDefault()
    if (isSubmitting) return

    const student = {
      full_name: form.full_name.trim(),
      email: form.email.trim(),
      phone: form.phone.trim(),
    }

    if (!student.full_name || !student.email || !student.phone) {
      setError('Full name, email, and phone are required.')
      return
    }

    setError('')
    setIsSubmitting(true)

    try {
      const createdStudent = await createStudent(student)
      onCreated(createdStudent)
    } catch (requestError) {
      if (requestError.status === 422) {
        setError('Please check the student details and try again.')
      } else {
        setError(requestError.message || 'Unable to add this student.')
      }
    } finally {
      setIsSubmitting(false)
    }
  }

  function handleBackdropClick(event) {
    if (event.target === event.currentTarget && !isSubmitting) onClose()
  }

  return (
    <Modal onClose={onClose} busy={isSubmitting} aria-labelledby="add-student-title"><div className="student-dialog-backdrop" onMouseDown={handleBackdropClick}>
      <section
        className="student-dialog"
        aria-labelledby="add-student-title"
      >
        <div className="student-dialog-header">
          <div>
            <span>ACADEMY STUDENT</span>
            <h2 id="add-student-title">Add Student</h2>
          </div>
          <button
            type="button"
            aria-label="Close add student dialog"
            onClick={onClose}
            disabled={isSubmitting}
          >
            <X size={18} strokeWidth={1.8} />
          </button>
        </div>

        <form className="student-form" onSubmit={handleSubmit}>
          {error && <div className="student-form-error" role="alert">{error}</div>}

          <label>
            <span>Full Name</span>
            <input
              ref={nameInputRef}
              type="text"
              name="full_name"
              value={form.full_name}
              onChange={updateField}
              autoComplete="name"
              required
            />
          </label>

          <label>
            <span>Email</span>
            <input
              type="email"
              name="email"
              value={form.email}
              onChange={updateField}
              autoComplete="email"
              required
            />
          </label>

          <label>
            <span>Phone</span>
            <input
              type="tel"
              name="phone"
              value={form.phone}
              onChange={updateField}
              autoComplete="tel"
              required
            />
          </label>

          <div className="student-form-actions">
            <button type="button" className="student-cancel" onClick={onClose} disabled={isSubmitting}>
              Cancel
            </button>
            <button type="submit" className="student-submit" disabled={isSubmitting}>
              {isSubmitting ? 'Adding...' : 'Add Student'}
            </button>
          </div>
        </form>
      </section>
    </div></Modal>
  )
}

function StudentsPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [students, setStudents] = useState([])
  const [search, setSearch] = useState('')
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [dialogOpen, setDialogOpen] = useState(false)
  const [selectedStudentId, setSelectedStudentId] = useState(null)
  const addButtonRef = useRef(null)

  useEffect(() => {
    let isCurrent = true

    async function loadStudents() {
      try {
        const data = await getStudents()
        if (isCurrent) setStudents(data)
      } catch (requestError) {
        if (isCurrent) setError(requestError.message || 'Unable to load students.')
      } finally {
        if (isCurrent) setIsLoading(false)
      }
    }

    loadStudents()
    return () => {
      isCurrent = false
    }
  }, [])

  const closeDialog = useCallback(() => {
    setDialogOpen(false)
    requestAnimationFrame(() => addButtonRef.current?.focus())
  }, [])

  const handleCreated = useCallback((student) => {
    setStudents((current) => [student, ...current])
    setSuccess(`${student.full_name} was added successfully.`)
    setDialogOpen(false)
    requestAnimationFrame(() => addButtonRef.current?.focus())
  }, [])

  const filteredStudents = useMemo(() => {
    const query = search.trim().toLowerCase()
    if (!query) return students

    return students.filter((student) => (
      student.full_name.toLowerCase().includes(query)
      || student.email.toLowerCase().includes(query)
      || student.phone.toLowerCase().includes(query)
    ))
  }, [search, students])

  const countLabel = `${filteredStudents.length} ${filteredStudents.length === 1 ? 'student' : 'students'}`
  const isDatabaseEmpty = !isLoading && !error && students.length === 0
  const hasNoMatches = !isLoading && !error && students.length > 0 && filteredStudents.length === 0
  const selectedStudent = students.find((student) => student.id === selectedStudentId) || null

  function openDialog() {
    setSuccess('')
    setDialogOpen(true)
  }

  useEffect(() => {
    if (searchParams.get('action') !== 'create') return
    setDialogOpen(true)
    setSuccess('')
    const next = new URLSearchParams(searchParams)
    next.delete('action')
    setSearchParams(next, { replace: true })
  }, [searchParams, setSearchParams])

  return (
    <div className="students-page admin-page core-page">
      <header className="students-page-header admin-page-header">
        <div>
          <span className="page-kicker admin-page-kicker">ACADEMY MANAGEMENT</span>
          <h2 className="admin-page-title">Students</h2>
          <p className="admin-page-description">Find students quickly and open their enrollment workspace.</p>
        </div>
        <button
          ref={addButtonRef}
          type="button"
          className="add-student-button admin-button"
          onClick={openDialog}
        >
          <Plus size={17} strokeWidth={1.8} />
          Add Student
        </button>
      </header>

      {error && <div className="students-alert students-alert-error admin-alert admin-alert--error" role="alert">{error}</div>}
      {success && <div className="students-alert students-alert-success admin-alert admin-alert--success" role="status">{success}</div>}

      <section className="students-panel admin-data-surface" aria-busy={isLoading} aria-label="Student directory">
        <div className="students-toolbar admin-filter-toolbar">
          <label className="students-search">
            <Search size={16} strokeWidth={1.8} aria-hidden="true" />
            <span className="visually-hidden">Search students</span>
            <input
              type="search"
              placeholder="Search students..."
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              disabled={isLoading || isDatabaseEmpty}
            />
          </label>
          <span className="students-count">{isLoading ? 'Loading students...' : countLabel}</span>
          <button type="button" className="admin-button admin-button--quiet" disabled={!search} onClick={() => setSearch('')}>Clear search</button>
        </div>

        {isLoading ? (
          <div className="students-loading" role="status" aria-label="Loading students">
            {[1, 2, 3, 4].map((row) => <span key={row} />)}
          </div>
        ) : isDatabaseEmpty ? (
          <div className="students-empty-state">
            <span className="students-empty-icon"><UserPlus size={24} strokeWidth={1.6} /></span>
            <h3>No students yet</h3>
            <p>Add your first Academy student to get started.</p>
            <button type="button" onClick={openDialog}>
              <Plus size={16} strokeWidth={1.8} /> Add Student
            </button>
          </div>
        ) : hasNoMatches ? (
          <div className="students-empty-state">
            <span className="students-empty-icon"><Search size={24} strokeWidth={1.6} /></span>
            <h3>No matching students</h3>
            <p>Try searching with a different name, email, or phone number.</p>
          </div>
        ) : error ? (
          <div className="students-empty-state students-unavailable">
            <span className="students-empty-icon"><Users size={24} strokeWidth={1.6} /></span>
            <h3>Student records unavailable</h3>
            <p>The page structure is ready while the request issue is resolved.</p>
          </div>
        ) : (
          <>
            <div className="students-table-wrap admin-table-scroll" tabIndex="0" role="region" aria-label="Students table">
              <table className="students-table admin-record-table"><caption className="visually-hidden">Registered students</caption>
                <thead>
                  <tr>
                    <th>Student</th>
                    <th>Email</th>
                    <th>Phone</th>
                    <th>Joined</th>
                    <th><span className="visually-hidden">Actions</span></th>
                  </tr>
                </thead>
                <tbody>
                  {filteredStudents.map((student) => (
                    <tr key={student.id}>
                      <td>
                        <div className="student-identity">
                          <span className="student-avatar">{getInitials(student.full_name)}</span>
                          <strong>{student.full_name}</strong>
                        </div>
                      </td>
                      <td>{student.email}</td>
                      <td>{student.phone}</td>
                      <td>{formatJoinedDate(student.created_at)}</td>
                      <td>
                        <button type="button" className="student-view admin-button admin-button--quiet" onClick={() => setSelectedStudentId(student.id)}>
                          <Eye size={15} aria-hidden="true" /> Open workspace
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="students-mobile-list">
              {filteredStudents.map((student) => (
                <article className="student-mobile-card" key={student.id}>
                  <span className="student-avatar">{getInitials(student.full_name)}</span>
                  <div>
                    <strong>{student.full_name}</strong>
                    <a href={`mailto:${student.email}`}>{student.email}</a>
                    <a href={`tel:${student.phone}`}>{student.phone}</a>
                    <span>Joined {formatJoinedDate(student.created_at)}</span>
                    <button type="button" onClick={() => setSelectedStudentId(student.id)}>
                      Open workspace <ChevronRight size={16} aria-hidden="true" />
                    </button>
                  </div>
                </article>
              ))}
            </div>
          </>
        )}
      </section>

      {dialogOpen && <StudentDialog onClose={closeDialog} onCreated={handleCreated} />}
      {selectedStudent && <StudentDrawer student={selectedStudent} onClose={() => setSelectedStudentId(null)} />}
    </div>
  )
}

export default StudentsPage
