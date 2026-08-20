import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Check, ChevronDown, ChevronRight, Copy, ExternalLink, Eye, GraduationCap, Plus, Search, UserPlus, Users, X } from 'lucide-react'
import { getCohorts } from '../../api/cohorts'
import { createEnrollmentConsent, getEnrollmentConsents } from '../../api/consents'
import { createEnrollment, getStudentEnrollments } from '../../api/enrollments'
import { createManualPayment, createPaymentLink, getEnrollmentPayments, updatePaymentStatus } from '../../api/payments'
import { getProducts } from '../../api/products'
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

function formatMoney(value) {
  const amount = Number(value)
  if (!Number.isFinite(amount)) return '--'
  return new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' }).format(amount)
}

function formatBillingCycle(value) {
  return value ? value.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase()) : '--'
}

const REQUIRED_CONSENTS = [
  { type: 'enrollment_agreement', label: 'Enrollment Agreement' },
  { type: 'risk_disclosure', label: 'Risk Disclosure' },
  { type: 'evaluation_terms', label: 'Evaluation Terms' },
]

function EnrollmentWorkflow({ enrollment, productName, cohortName, onRefreshEnrollments }) {
  const [consents, setConsents] = useState([])
  const [payments, setPayments] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [recordingType, setRecordingType] = useState('')
  const [documentUrl, setDocumentUrl] = useState('')
  const [mutation, setMutation] = useState('')
  const [payingPaymentId, setPayingPaymentId] = useState('')
  const [paymentReference, setPaymentReference] = useState('')
  const [paymentLink, setPaymentLink] = useState('')

  async function loadPayments() {
    const data = await getEnrollmentPayments(enrollment.id)
    setPayments(data)
  }

  useEffect(() => {
    let isCurrent = true
    async function loadWorkflow() {
      try {
        const [consentData, paymentData] = await Promise.all([
          getEnrollmentConsents(enrollment.id), getEnrollmentPayments(enrollment.id),
        ])
        if (isCurrent) { setConsents(consentData); setPayments(paymentData) }
      } catch (requestError) {
        if (isCurrent) setError(requestError.message || 'Unable to load consent and payment details.')
      } finally {
        if (isCurrent) setIsLoading(false)
      }
    }
    loadWorkflow()
    return () => { isCurrent = false }
  }, [enrollment.id])

  const signedTypes = new Set(consents.map((consent) => consent.document_type))
  const missingCount = REQUIRED_CONSENTS.filter(({ type }) => !signedTypes.has(type)).length
  const allConsentsComplete = missingCount === 0
  const hasPaidPayment = payments.some((payment) => payment.status === 'paid')
  const isReadOnly = ['completed', 'withdrawn'].includes(enrollment.status)
  const canCollectPayment = allConsentsComplete && !hasPaidPayment && !isReadOnly && enrollment.status !== 'active'

  async function handleRecordConsent(event) {
    event.preventDefault()
    if (mutation || !recordingType || !documentUrl.trim() || signedTypes.has(recordingType)) return
    setError(''); setSuccess(''); setMutation(`consent:${recordingType}`)
    try {
      const consent = await createEnrollmentConsent(enrollment.id, {
        document_type: recordingType, document_url: documentUrl.trim(), ip_address: null,
      })
      setConsents((current) => [consent, ...current])
      setSuccess(`${REQUIRED_CONSENTS.find(({ type }) => type === recordingType)?.label} recorded.`)
      setRecordingType(''); setDocumentUrl('')
    } catch (requestError) {
      setError(requestError.message || 'Unable to record consent.')
    } finally { setMutation('') }
  }

  async function handleCreateManualPayment() {
    if (mutation || !canCollectPayment) return
    setError(''); setSuccess(''); setMutation('manual')
    try {
      const payment = await createManualPayment(enrollment.id, { amount: enrollment.fee_amount, gateway_ref: null })
      setPayments((current) => [payment, ...current])
      setSuccess('Manual payment created. Status: Pending.')
    } catch (requestError) { setError(requestError.message || 'Unable to create payment.') }
    finally { setMutation('') }
  }

  async function handleMarkPaid(paymentId) {
    if (mutation) return
    setError(''); setSuccess(''); setMutation(`paid:${paymentId}`)
    try {
      const payment = await updatePaymentStatus(paymentId, {
        status: 'paid', gateway_ref: paymentReference.trim() || null,
      })
      setPayments((current) => current.map((item) => item.id === payment.id ? payment : item))
      await onRefreshEnrollments()
      setPayingPaymentId(''); setPaymentReference('')
      setSuccess('Payment marked as paid. Enrollment status refreshed.')
    } catch (requestError) { setError(requestError.message || 'Unable to mark payment as paid.') }
    finally { setMutation('') }
  }

  async function handleCreateLink() {
    if (mutation || !canCollectPayment) return
    setError(''); setSuccess(''); setMutation('link')
    try {
      const link = await createPaymentLink(enrollment.id)
      setPaymentLink(link.payment_link_url)
      await loadPayments()
      setSuccess('Razorpay payment link created. Payment remains Pending.')
    } catch (requestError) { setError(requestError.message || 'Unable to create payment link.') }
    finally { setMutation('') }
  }

  return (
    <div className="enrollment-workflow">
      <div className="enrollment-detail-summary">
        <div><span>Product</span><strong>{productName}</strong></div>
        <div><span>Cohort</span><strong>{cohortName}</strong></div>
        <div><span>Fee</span><strong>{formatMoney(enrollment.fee_amount)}</strong></div>
        <div><span>Enrolled</span><strong>{formatJoinedDate(enrollment.enrolled_at)}</strong></div>
      </div>
      {error && <div className="student-drawer-alert student-drawer-error" role="alert">{error}</div>}
      {success && <div className="student-drawer-alert student-drawer-success" role="status">{success}</div>}
      {isLoading ? <div className="enrollment-workflow-loading" role="status">Loading consent and payment details...</div> : (
        <>
          <section className="consent-section">
            <h4>Legal Consents</h4>
            <p className={allConsentsComplete ? 'consent-readiness complete' : 'consent-readiness'}>
              {allConsentsComplete ? 'All required consents completed' : `${missingCount} required ${missingCount === 1 ? 'consent' : 'consents'} remaining`}
            </p>
            <div className="consent-checklist">
              {REQUIRED_CONSENTS.map(({ type, label }) => {
                const consent = consents.find((item) => item.document_type === type)
                return <div className="consent-item" key={type}>
                  <div className={consent ? 'consent-icon signed' : 'consent-icon'}>{consent ? <Check size={14} /> : '!'}</div>
                  <div><strong>{label}</strong>{consent ? <span>Signed {formatJoinedDate(consent.signed_at)}</span> : <span>Missing</span>}</div>
                  {consent ? <a href={consent.document_url} target="_blank" rel="noreferrer">Document <ExternalLink size={12} /></a> : (
                    <button type="button" onClick={() => { setRecordingType(type); setDocumentUrl(''); setError('') }} disabled={Boolean(mutation)}>Record</button>
                  )}
                </div>
              })}
            </div>
            {recordingType && !signedTypes.has(recordingType) && (
              <form className="consent-record-form" onSubmit={handleRecordConsent}>
                <label><span>Signed document URL</span><input type="url" value={documentUrl} onChange={(event) => setDocumentUrl(event.target.value)} placeholder="https://..." disabled={Boolean(mutation)} required /></label>
                <div><button type="button" onClick={() => { setRecordingType(''); setDocumentUrl('') }} disabled={Boolean(mutation)}>Cancel</button><button type="submit" disabled={Boolean(mutation) || !documentUrl.trim()}>{mutation.startsWith('consent:') ? 'Recording...' : 'Record Consent'}</button></div>
              </form>
            )}
          </section>

          <section className="payment-section">
            <h4>Payment</h4>
            {!allConsentsComplete && <p className="payment-blocked-note">Complete all required consents before collecting payment.</p>}
            {paymentLink && <div className="payment-link-block"><a href={paymentLink} target="_blank" rel="noreferrer">Open Payment Link <ExternalLink size={13} /></a><button type="button" onClick={() => navigator.clipboard.writeText(paymentLink)}><Copy size={13} /> Copy Link</button></div>}
            <div className="payment-history">
              {payments.length === 0 ? <p>No payments recorded.</p> : payments.map((payment) => (
                <article className="payment-card" key={payment.id}>
                  <div><strong>{formatMoney(payment.amount)} <small>{payment.currency}</small></strong><span className={`payment-status payment-status-${payment.status}`}>{formatBillingCycle(payment.status)}</span></div>
                  <p>{formatBillingCycle(payment.source)}{payment.gateway_ref ? ` · Ref: ${payment.gateway_ref}` : ''}{payment.gateway_order_id ? ` · Order: ${payment.gateway_order_id}` : ''}</p>
                  {payment.paid_at && <p>Paid {formatJoinedDate(payment.paid_at)}</p>}
                  {payment.status === 'pending' && payment.source === 'manual' && allConsentsComplete && !hasPaidPayment && !isReadOnly && enrollment.status !== 'active' && (
                    payingPaymentId === payment.id ? <div className="mark-paid-form"><input value={paymentReference} onChange={(event) => setPaymentReference(event.target.value)} placeholder="Optional receipt / UTR / reference" disabled={Boolean(mutation)} /><button type="button" onClick={() => handleMarkPaid(payment.id)} disabled={Boolean(mutation)}>{mutation === `paid:${payment.id}` ? 'Marking Paid...' : 'Confirm Paid'}</button><button type="button" onClick={() => { setPayingPaymentId(''); setPaymentReference('') }} disabled={Boolean(mutation)}>Cancel</button></div> : <button type="button" className="mark-paid-button" onClick={() => setPayingPaymentId(payment.id)} disabled={Boolean(mutation)}>Mark as Paid</button>
                  )}
                </article>
              ))}
            </div>
            {canCollectPayment && <div className="payment-actions"><button type="button" onClick={handleCreateManualPayment} disabled={Boolean(mutation)}>{mutation === 'manual' ? 'Creating Payment...' : 'Create Manual Payment'}</button><button type="button" onClick={handleCreateLink} disabled={Boolean(mutation)}>{mutation === 'link' ? 'Creating Link...' : 'Create Payment Link'}</button></div>}
            {(hasPaidPayment || enrollment.status === 'active') && <p className="payment-complete-note"><Check size={14} /> Enrollment payment completed</p>}
            {isReadOnly && <p className="payment-blocked-note">This enrollment is read-only.</p>}
          </section>
        </>
      )}
    </div>
  )
}

function StudentDrawer({ student, onClose }) {
  const [enrollments, setEnrollments] = useState([])
  const [expandedEnrollmentId, setExpandedEnrollmentId] = useState('')
  const [products, setProducts] = useState([])
  const [cohorts, setCohorts] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [formOpen, setFormOpen] = useState(false)
  const [productId, setProductId] = useState('')
  const [cohortId, setCohortId] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [formError, setFormError] = useState('')
  const [success, setSuccess] = useState('')
  const closeButtonRef = useRef(null)

  useEffect(() => {
    closeButtonRef.current?.focus()
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => { document.body.style.overflow = previousOverflow }
  }, [])

  useEffect(() => {
    let isCurrent = true
    async function loadEnrollmentData() {
      try {
        const [enrollmentData, productData, cohortData] = await Promise.all([
          getStudentEnrollments(student.id), getProducts(), getCohorts(),
        ])
        if (!isCurrent) return
        setEnrollments(enrollmentData)
        setProducts(productData)
        setCohorts(cohortData)
      } catch (requestError) {
        if (isCurrent) setLoadError(requestError.message || 'Unable to load enrollment information.')
      } finally {
        if (isCurrent) setIsLoading(false)
      }
    }
    loadEnrollmentData()
    return () => { isCurrent = false }
  }, [student.id])

  useEffect(() => {
    function handleKeyDown(event) {
      if (event.key === 'Escape' && !isSubmitting) onClose()
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [isSubmitting, onClose])

  const academyProducts = products.filter((product) => product.type === 'academy' && product.is_active)
  const selectedProduct = academyProducts.find((product) => product.id === productId)
  const productNames = new Map(products.map((product) => [product.id, product.name]))
  const cohortNames = new Map(cohorts.map((cohort) => [cohort.id, cohort.name]))

  function resetForm() {
    setFormOpen(false)
    setProductId('')
    setCohortId('')
    setFormError('')
  }

  async function refreshEnrollments() {
    const enrollmentData = await getStudentEnrollments(student.id)
    setEnrollments(enrollmentData)
  }

  async function handleEnrollmentSubmit(event) {
    event.preventDefault()
    if (isSubmitting) return
    if (!productId || !cohortId) {
      setFormError('Select an Academy product and cohort.')
      return
    }
    setFormError('')
    setSuccess('')
    setIsSubmitting(true)
    try {
      const enrollment = await createEnrollment({
        student_id: student.id,
        product_id: productId,
        cohort_id: cohortId,
      })
      setEnrollments((current) => [enrollment, ...current])
      setExpandedEnrollmentId(enrollment.id)
      resetForm()
      setSuccess(`${productNames.get(enrollment.product_id) || 'Academy'} enrollment created successfully. Status: Pending.`)
    } catch (requestError) {
      setFormError(requestError.message || 'Unable to enroll this student.')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="student-drawer-backdrop" onMouseDown={(event) => {
      if (event.target === event.currentTarget && !isSubmitting) onClose()
    }}>
      <aside className="student-drawer" role="dialog" aria-modal="true" aria-labelledby="student-drawer-title">
        <header className="student-drawer-header">
          <div><span>STUDENT DETAILS</span><h2 id="student-drawer-title">{student.full_name}</h2></div>
          <button ref={closeButtonRef} type="button" aria-label="Close student details" onClick={onClose} disabled={isSubmitting}>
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

          <section className="student-enrollments-section">
            <div className="student-enrollments-heading">
              <div><span>ACADEMY</span><h3>Academy Enrollments</h3></div>
              {!formOpen && !isLoading && !loadError && (
                <button type="button" onClick={() => { setFormOpen(true); setSuccess('') }}>
                  <Plus size={15} /> Enroll in Academy
                </button>
              )}
            </div>

            {success && <div className="student-drawer-alert student-drawer-success" role="status">{success}</div>}
            {loadError && <div className="student-drawer-alert student-drawer-error" role="alert">{loadError}</div>}

            {formOpen && (
              <form className="academy-enrollment-form" onSubmit={handleEnrollmentSubmit}>
                <h4>New Academy Enrollment</h4>
                {formError && <div className="student-drawer-alert student-drawer-error" role="alert">{formError}</div>}
                <label><span>Academy Product</span>
                  <select value={productId} onChange={(event) => setProductId(event.target.value)} disabled={isSubmitting} required>
                    <option value="">Select a product</option>
                    {academyProducts.map((product) => <option key={product.id} value={product.id}>{product.name}</option>)}
                  </select>
                </label>
                {selectedProduct && (
                  <div className="academy-product-summary">
                    <strong>{formatMoney(selectedProduct.price)}</strong>
                    <span>{formatBillingCycle(selectedProduct.billing_cycle)}{selectedProduct.duration_months ? ` · ${selectedProduct.duration_months} months` : ''}</span>
                  </div>
                )}
                {!academyProducts.length && <p className="student-form-note">No active Academy products are available.</p>}
                <label><span>Cohort</span>
                  <select value={cohortId} onChange={(event) => setCohortId(event.target.value)} disabled={isSubmitting} required>
                    <option value="">Select a cohort</option>
                    {cohorts.map((cohort) => (
                      <option key={cohort.id} value={cohort.id}>{cohort.name} · {cohort.city} · {formatJoinedDate(cohort.start_date)}–{formatJoinedDate(cohort.end_date)}</option>
                    ))}
                  </select>
                </label>
                {!cohorts.length && <p className="student-form-note">No cohorts are available.</p>}
                <div className="academy-enrollment-actions">
                  <button type="button" onClick={resetForm} disabled={isSubmitting}>Cancel</button>
                  <button type="submit" disabled={isSubmitting || !productId || !cohortId || !academyProducts.length}>
                    {isSubmitting ? 'Enrolling...' : 'Create Enrollment'}
                  </button>
                </div>
              </form>
            )}

            {isLoading ? (
              <div className="student-enrollments-loading" role="status">Loading enrollments...</div>
            ) : !loadError && enrollments.length === 0 ? (
              <div className="student-enrollments-empty"><GraduationCap size={22} /><strong>No Academy enrollments yet</strong><span>Use Enroll in Academy to create a pending enrollment.</span></div>
            ) : !loadError ? (
              <div className="student-enrollment-list">
                {enrollments.map((enrollment) => (
                  <article className="student-enrollment-card" key={enrollment.id}>
                    <button
                      type="button"
                      className="student-enrollment-toggle"
                      aria-expanded={expandedEnrollmentId === enrollment.id}
                      onClick={() => setExpandedEnrollmentId((current) => current === enrollment.id ? '' : enrollment.id)}
                    >
                      <span><strong>{productNames.get(enrollment.product_id) || 'Unknown product'}</strong><small>{enrollment.cohort_id ? cohortNames.get(enrollment.cohort_id) || 'Unknown cohort' : 'No cohort'}</small></span>
                      <span className={`enrollment-status enrollment-status-${enrollment.status}`}>{formatBillingCycle(enrollment.status)}</span>
                      <ChevronDown size={16} className="student-enrollment-chevron" />
                    </button>
                    {expandedEnrollmentId === enrollment.id && (
                      <EnrollmentWorkflow
                        enrollment={enrollment}
                        productName={productNames.get(enrollment.product_id) || 'Unknown product'}
                        cohortName={enrollment.cohort_id ? cohortNames.get(enrollment.cohort_id) || 'Unknown cohort' : 'No cohort'}
                        onRefreshEnrollments={refreshEnrollments}
                      />
                    )}
                  </article>
                ))}
              </div>
            ) : null}
          </section>
        </div>
      </aside>
    </div>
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
    <div className="student-dialog-backdrop" onMouseDown={handleBackdropClick}>
      <section
        className="student-dialog"
        role="dialog"
        aria-modal="true"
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
    </div>
  )
}

function StudentsPage() {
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

  return (
    <div className="students-page">
      <header className="students-page-header">
        <div>
          <span className="page-kicker">ACADEMY MANAGEMENT</span>
          <h2>Students</h2>
          <p>Manage registered Academy students.</p>
        </div>
        <button
          ref={addButtonRef}
          type="button"
          className="add-student-button"
          onClick={openDialog}
        >
          <Plus size={17} strokeWidth={1.8} />
          Add Student
        </button>
      </header>

      {error && <div className="students-alert students-alert-error" role="alert">{error}</div>}
      {success && <div className="students-alert students-alert-success" role="status">{success}</div>}

      <section className="students-panel" aria-busy={isLoading}>
        <div className="students-toolbar">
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
            <div className="students-table-wrap">
              <table className="students-table">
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
                        <button type="button" className="student-view" onClick={() => setSelectedStudentId(student.id)}>
                          <Eye size={15} aria-hidden="true" /> View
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
                      View Student <ChevronRight size={16} aria-hidden="true" />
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
