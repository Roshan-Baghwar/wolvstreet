import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { Check, Copy, ExternalLink, GraduationCap, Plus } from 'lucide-react'
import { getCohorts } from '../../api/cohorts'
import { getConsentDocument, getEnrollmentConsents, uploadConsentDocument } from '../../api/consents'
import { createEnrollment, getStudentEnrollments } from '../../api/enrollments'
import { createManualPayment, createPaymentLink, getEnrollmentPayments, updatePaymentStatus } from '../../api/payments'
import { getProducts } from '../../api/products'
import './StudentEnrollmentWorkspace.css'

function formatDate(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '--'
  return new Intl.DateTimeFormat('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }).format(date)
}

function formatMoney(value) {
  const amount = Number(value)
  if (!Number.isFinite(amount)) return '--'
  return new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' }).format(amount)
}

function formatLabel(value) {
  return value ? value.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase()) : '--'
}

const REQUIRED_CONSENTS = [
  { type: 'enrollment_agreement', label: 'Enrollment Agreement' },
  { type: 'risk_disclosure', label: 'Risk Disclosure' },
  { type: 'evaluation_terms', label: 'Evaluation Terms' },
]

function EnrollmentOperations({ enrollment, onRefreshEnrollments }) {
  const [consents, setConsents] = useState([])
  const [payments, setPayments] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [recordingType, setRecordingType] = useState('')
  const [documentFile, setDocumentFile] = useState(null)
  const [viewingConsentId, setViewingConsentId] = useState('')
  const [mutation, setMutation] = useState('')
  const [payingPaymentId, setPayingPaymentId] = useState('')
  const [paymentReference, setPaymentReference] = useState('')
  const [paymentLink, setPaymentLink] = useState('')
  const [paymentStateKnown, setPaymentStateKnown] = useState(false)

  async function refreshPayments() {
    setPaymentLink(''); setPaymentStateKnown(false)
    const [rows] = await Promise.all([getEnrollmentPayments(enrollment.id), onRefreshEnrollments()])
    setPayments(rows); setPaymentStateKnown(true)
  }
  async function handleRefreshPayments() {
    if (mutation) return
    setMutation('refresh'); setError(''); setSuccess('')
    try { await refreshPayments() } catch (e) { setError(e.message || 'Unable to refresh payments.') }
    finally { setMutation('') }
  }

  useEffect(() => {
    let current = true
    Promise.all([getEnrollmentConsents(enrollment.id), getEnrollmentPayments(enrollment.id)])
      .then(([consentData, paymentData]) => { if (current) { setConsents(consentData); setPayments(paymentData); setPaymentStateKnown(true) } })
      .catch((requestError) => { if (current) setError(requestError.message || 'Unable to load consent and payment details.') })
      .finally(() => { if (current) setIsLoading(false) })
    return () => { current = false }
  }, [enrollment.id])

  const signedTypes = new Set(consents.map((consent) => consent.document_type))
  const missingCount = REQUIRED_CONSENTS.filter(({ type }) => !signedTypes.has(type)).length
  const allConsentsComplete = missingCount === 0
  const hasPaidPayment = payments.some((payment) => payment.status === 'paid')
  const isReadOnly = ['completed', 'withdrawn'].includes(enrollment.status)
  const canCollectPayment = paymentStateKnown && allConsentsComplete && !hasPaidPayment && !isReadOnly
  const pendingManual = payments.some(p => p.status === 'pending' && p.source === 'manual')
  const pendingGateway = payments.some(p => p.status === 'pending' && p.source === 'gateway_link')

  async function handleRecordConsent(event) {
    event.preventDefault()
    if (mutation || isReadOnly || !recordingType || !documentFile || signedTypes.has(recordingType)) return
    setError(''); setSuccess(''); setMutation(`consent:${recordingType}`)
    try {
      const consent = await uploadConsentDocument(enrollment.id, recordingType, documentFile)
      setConsents((current) => [consent, ...current])
      setSuccess(`${REQUIRED_CONSENTS.find(({ type }) => type === recordingType)?.label} recorded.`)
      setRecordingType(''); setDocumentFile(null)
    } catch (requestError) { setError(requestError.message || 'Unable to record consent.') }
    finally { setMutation('') }
  }

  async function handleViewDocument(consent) {
    if (viewingConsentId) return
    const viewer = window.open('', '_blank')
    if (viewer) viewer.opener = null
    setError(''); setViewingConsentId(consent.id)
    try {
      const blob = await getConsentDocument(consent.id)
      const objectUrl = URL.createObjectURL(blob)
      if (viewer) viewer.location.href = objectUrl
      else setError('The browser blocked the document viewer. Allow pop-ups and try again.')
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 60000)
    } catch (requestError) { viewer?.close(); setError(requestError.message || 'Unable to open the signed document.') }
    finally { setViewingConsentId('') }
  }

  async function handleCreateManualPayment() {
    if (mutation || !canCollectPayment) return
    setError(''); setSuccess(''); setMutation('manual')
    try {
      await createManualPayment(enrollment.id, { amount: enrollment.fee_amount, gateway_ref: null })
      await refreshPayments()
      setSuccess('Manual payment created. Status: Pending.')
    } catch (requestError) { setPaymentLink(''); try { await refreshPayments() } catch { setPaymentStateKnown(false) }; setError(requestError.message || 'Unable to create payment.') }
    finally { setMutation('') }
  }

  async function handleMarkPaid(paymentId) {
    if (mutation) return
    setError(''); setSuccess(''); setMutation(`paid:${paymentId}`)
    try {
      await updatePaymentStatus(paymentId, { status: 'paid', gateway_ref: paymentReference.trim() || null })
      await refreshPayments()
      setPayingPaymentId(''); setPaymentReference('')
      setSuccess('Payment marked as paid. Enrollment status refreshed.')
    } catch (requestError) { setPaymentLink(''); try { await refreshPayments() } catch { setPaymentStateKnown(false) }; setError(requestError.message || 'Unable to mark payment as paid.') }
    finally { setMutation('') }
  }

  async function handleMarkFailed(paymentId) {
    if (mutation || !window.confirm('Mark this manual attempt Failed only if no payment was collected. This allows a new collection attempt.')) return
    setError(''); setSuccess(''); setMutation(`failed:${paymentId}`)
    try {
      await updatePaymentStatus(paymentId, { status: 'failed' })
      await refreshPayments()
      setPayingPaymentId(''); setPaymentReference('')
      setSuccess('Manual attempt marked Failed. You can create a new payment attempt.')
    } catch (requestError) {
      setPaymentLink('')
      try { await refreshPayments() } catch { setPaymentStateKnown(false) }
      setError(requestError.message || 'Unable to update payment.')
    } finally { setMutation('') }
  }

  async function handleCreateLink() {
    if (mutation || !canCollectPayment) return
    setError(''); setSuccess(''); setMutation('link')
    try {
      const link = await createPaymentLink(enrollment.id)
      await refreshPayments()
      const rows = await getEnrollmentPayments(enrollment.id)
      setPayments(rows)
      if (!rows.some(p => p.status === 'paid')) setPaymentLink(link.payment_link_url)
      setSuccess(rows.some(p => p.status === 'paid') ? 'Course payment received. Payment state refreshed.' : 'Existing payment link retrieved or created. Payment remains Pending.')
    } catch (requestError) { setPaymentLink(''); try { await refreshPayments() } catch { setPaymentStateKnown(false) }; setError(requestError.message || 'Unable to create payment link.') }
    finally { setMutation('') }
  }

  if (isLoading) return <div className="workspace-loading" role="status">Loading consent and payment details...</div>

  return <div className="enrollment-operations">
    {error && <div className="workspace-alert error" role="alert">{error}</div>}
    {success && <div className="workspace-alert success" role="status">{success}</div>}
    <div className="operations-grid">
      <section className="workspace-consents">
        <div className="workspace-section-heading"><div><span>REQUIREMENTS</span><h4>Legal Consents</h4></div><strong className={allConsentsComplete ? 'ready' : ''}>{allConsentsComplete ? 'Complete' : `${missingCount} missing`}</strong></div>
        <div className="workspace-consent-list">{REQUIRED_CONSENTS.map(({ type, label }) => {
          const consent = consents.find((item) => item.document_type === type)
          return <div className="workspace-consent-row" key={type}>
            <span className={consent ? 'consent-check signed' : 'consent-check'}>{consent ? <Check size={14} /> : '!'}</span>
            <div><strong>{label}</strong><span>{consent ? `Recorded ${formatDate(consent.signed_at)}${consent.document_original_name ? ` · ${consent.document_original_name}` : ''}` : 'Missing'}</span></div>
            {consent ? (consent.has_stored_document ? <button type="button" onClick={() => handleViewDocument(consent)} disabled={Boolean(viewingConsentId)}>{viewingConsentId === consent.id ? 'Opening...' : 'View signed document'} <ExternalLink size={12} /></button> : <a href={consent.document_url} target="_blank" rel="noreferrer">Legacy document <ExternalLink size={12} /></a>) : !isReadOnly && <button type="button" onClick={() => { setRecordingType(type); setDocumentFile(null); setError('') }} disabled={Boolean(mutation)}>Record Consent</button>}
          </div>
        })}</div>
        {!isReadOnly && recordingType && !signedTypes.has(recordingType) && <form className="workspace-consent-form" onSubmit={handleRecordConsent}>
          <strong>Record {REQUIRED_CONSENTS.find(({ type }) => type === recordingType)?.label}</strong>
          <label><span>Select signed PDF</span><input type="file" accept="application/pdf,.pdf" onChange={(event) => setDocumentFile(event.target.files?.[0] || null)} disabled={Boolean(mutation)} required /><small>PDF only · Maximum 10 MiB</small></label>
          {documentFile && <span className="selected-consent-file">Selected: {documentFile.name}</span>}
          <div><button type="button" onClick={() => { setRecordingType(''); setDocumentFile(null) }} disabled={Boolean(mutation)}>Cancel</button><button type="submit" disabled={Boolean(mutation) || !documentFile}>{mutation.startsWith('consent:') ? 'Uploading...' : 'Upload / Record Consent'}</button></div>
        </form>}
      </section>

      <section className="workspace-payments">
        <div className="workspace-section-heading"><div><span>FINANCE</span><h4>Academy Course Payment</h4></div><button type="button" onClick={handleRefreshPayments} disabled={Boolean(mutation)}>{mutation === 'refresh' ? 'Refreshing…' : 'Refresh Payments'}</button></div>
        {!allConsentsComplete && !hasPaidPayment && !isReadOnly && <p className="workspace-note warning">Complete all required consents before collecting payment.</p>}
        {paymentLink && canCollectPayment && !mutation && <div className="workspace-payment-link"><a href={paymentLink} target="_blank" rel="noreferrer">Open Payment Link <ExternalLink size={13} /></a><button type="button" onClick={async () => { setError(''); setSuccess(''); try { await navigator.clipboard.writeText(paymentLink); setSuccess('Payment link copied') } catch { setError('Unable to copy the payment link. Use Open Payment Link, then copy its address.') } }}><Copy size={13} /> Copy Link</button></div>}
        <div className="workspace-payment-history">{payments.length === 0 ? <p>No payments recorded.</p> : payments.map((payment) => <article key={payment.id}>
          <div><strong>{formatMoney(payment.amount)} <small>{payment.currency}</small></strong><span className={`workspace-payment-status ${payment.status}`}>{formatLabel(payment.status)}</span></div>
          <p>{formatLabel(payment.source)}{payment.gateway_ref ? ` · Ref: ${payment.gateway_ref}` : ''}{payment.gateway_order_id ? ` · Order: ${payment.gateway_order_id}` : ''}</p>
          {payment.source === 'gateway_link' && payment.status === 'pending' && !payment.gateway_order_id && <p className="workspace-note warning">Gateway outcome unknown. Reconcile payment reference {payment.id} before retrying.</p>}
          {payment.consent_warning && <p className="workspace-note warning">Payment received before required consents were complete.</p>}
            {payment.paid_at && <p>Paid {formatDate(payment.paid_at)}</p>}
            {payment.status === 'pending' && payment.source === 'manual' && !isReadOnly && !hasPaidPayment && paymentStateKnown && <button type="button" onClick={() => handleMarkFailed(payment.id)} disabled={Boolean(mutation)}>Mark Failed</button>}
          {payment.status === 'pending' && payment.source === 'manual' && allConsentsComplete && !hasPaidPayment && !isReadOnly && paymentStateKnown && !pendingGateway && (payingPaymentId === payment.id ? <div className="workspace-mark-paid"><label>Payment reference<input value={paymentReference} onChange={(event) => setPaymentReference(event.target.value)} placeholder="Optional receipt / UTR / reference" disabled={Boolean(mutation)} /></label><button type="button" onClick={() => handleMarkPaid(payment.id)} disabled={Boolean(mutation)}>{mutation === `paid:${payment.id}` ? 'Marking Paid...' : 'Confirm Paid'}</button><button type="button" onClick={() => { setPayingPaymentId(''); setPaymentReference('') }} disabled={Boolean(mutation)}>Cancel</button></div> : <button type="button" className="workspace-mark-button" onClick={() => setPayingPaymentId(payment.id)} disabled={Boolean(mutation)}>Mark as Paid</button>)}
        </article>)}</div>
        {canCollectPayment && <div className="workspace-payment-actions">{!pendingManual && !pendingGateway && <button type="button" onClick={handleCreateManualPayment} disabled={Boolean(mutation)}>{mutation === 'manual' ? 'Creating Payment...' : 'Create Manual Payment'}</button>}{!pendingManual && <button type="button" onClick={handleCreateLink} disabled={Boolean(mutation)}>{mutation === 'link' ? 'Creating Link...' : pendingGateway ? 'Retrieve Existing Link' : 'Create Payment Link'}</button>}</div>}
        {hasPaidPayment && <p className="workspace-note complete"><Check size={14} /> Enrollment payment completed</p>}
        {isReadOnly && <p className="workspace-note warning">This enrollment is read-only.</p>}
      </section>
    </div>
  </div>
}

export default function StudentEnrollmentWorkspace({ student }) {
  const [enrollments, setEnrollments] = useState([])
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

  useEffect(() => {
    let current = true
    Promise.all([getStudentEnrollments(student.id), getProducts(), getCohorts()])
      .then(([enrollmentData, productData, cohortData]) => { if (current) { setEnrollments(enrollmentData); setProducts(productData); setCohorts(cohortData) } })
      .catch((requestError) => { if (current) setLoadError(requestError.message || 'Unable to load enrollment information.') })
      .finally(() => { if (current) setIsLoading(false) })
    return () => { current = false }
  }, [student.id])

  const academyProducts = useMemo(() => products.filter((product) => product.type === 'academy' && product.is_active && product.billing_cycle === 'one_time' && product.duration_months > 0), [products])
  const selectedProduct = academyProducts.find((product) => product.id === productId)
  const productNames = new Map(products.map((product) => [product.id, product.name]))
  const cohortNames = new Map(cohorts.map((cohort) => [cohort.id, `${cohort.name} · ${cohort.city}`]))

  async function refreshEnrollments() { setEnrollments(await getStudentEnrollments(student.id)) }
  function resetForm() { setFormOpen(false); setProductId(''); setCohortId(''); setFormError('') }
  async function handleEnrollmentSubmit(event) {
    event.preventDefault()
    if (isSubmitting || !productId || !cohortId) return
    setFormError(''); setSuccess(''); setIsSubmitting(true)
    try {
      const enrollment = await createEnrollment({ student_id: student.id, product_id: productId, cohort_id: cohortId })
      setEnrollments((current) => [enrollment, ...current]); resetForm()
      setSuccess(`${productNames.get(enrollment.product_id) || 'Academy'} enrollment created successfully. Status: Pending.`)
    } catch (requestError) { setFormError(requestError.message || 'Unable to enroll this student.') }
    finally { setIsSubmitting(false) }
  }

  return <section className="student-workspace-enrollments">
    <div className="workspace-heading"><div><span>ACADEMY</span><h2>Enrollments</h2><p>Manage admission requirements and payment activation.</p></div>{!formOpen && !isLoading && !loadError && <button type="button" onClick={() => { setFormOpen(true); setSuccess('') }}><Plus size={16} /> Enroll in Academy</button>}</div>
    {success && <div className="workspace-alert success" role="status">{success}</div>}
    {loadError && <div className="workspace-alert error" role="alert">{loadError}</div>}
    {formOpen && <form className="workspace-enrollment-form" onSubmit={handleEnrollmentSubmit}>
      <div><span>NEW ENROLLMENT</span><h3>Enroll in Academy</h3></div>
      {formError && <div className="workspace-alert error" role="alert">{formError}</div>}
      <label><span>Academy Product</span><select value={productId} onChange={(event) => setProductId(event.target.value)} disabled={isSubmitting} required><option value="">Select a product</option>{academyProducts.map((product) => <option key={product.id} value={product.id}>{product.name}</option>)}</select></label>
      <label><span>Cohort</span><select value={cohortId} onChange={(event) => setCohortId(event.target.value)} disabled={isSubmitting} required><option value="">Select a cohort</option>{cohorts.map((cohort) => <option key={cohort.id} value={cohort.id}>{cohort.name} · {cohort.city} · {formatDate(cohort.start_date)}–{formatDate(cohort.end_date)}</option>)}</select></label>
      {selectedProduct && <div className="workspace-product-summary"><strong>{formatMoney(selectedProduct.price)}</strong><span>{formatLabel(selectedProduct.billing_cycle)}{selectedProduct.duration_months ? ` · ${selectedProduct.duration_months} months` : ''}</span></div>}
      {!academyProducts.length && <p className="workspace-note warning">No active Academy products are available.</p>}
      {!cohorts.length && <p className="workspace-note warning">No cohorts are available.</p>}
      <div className="workspace-form-actions"><button type="button" onClick={resetForm} disabled={isSubmitting}>Cancel</button><button type="submit" disabled={isSubmitting || !productId || !cohortId || !academyProducts.length}>{isSubmitting ? 'Enrolling...' : 'Create Enrollment'}</button></div>
    </form>}
    {isLoading ? <div className="workspace-loading" role="status">Loading enrollments...</div> : !loadError && enrollments.length === 0 ? <div className="workspace-empty"><GraduationCap size={25} /><strong>No Academy enrollments yet</strong><span>Use Enroll in Academy to create a pending enrollment.</span></div> : !loadError && <div className="workspace-enrollment-list">{enrollments.map((enrollment) => <article className="workspace-enrollment-card" key={enrollment.id}>
      <header><div><span>ACADEMY ENROLLMENT</span><h3>{productNames.get(enrollment.product_id) || 'Unknown product'}</h3></div><span className={`workspace-enrollment-status ${enrollment.status}`}>{formatLabel(enrollment.status)}</span></header>
      <dl><div><dt>Cohort</dt><dd>{enrollment.cohort_id ? cohortNames.get(enrollment.cohort_id) || 'Unknown cohort' : 'No cohort'}</dd></div><div><dt>Fee</dt><dd>{formatMoney(enrollment.fee_amount)}</dd></div><div><dt>Enrolled</dt><dd>{formatDate(enrollment.enrolled_at)}</dd></div></dl>
      {products.find(product => product.id === enrollment.product_id)?.type === 'academy' && <p><Link to={`/admin/enrollments/${enrollment.id}/evaluation`}>Manage Evaluation</Link></p>}
      <EnrollmentOperations enrollment={enrollment} onRefreshEnrollments={refreshEnrollments} />
    </article>)}</div>}
  </section>
}
