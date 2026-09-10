import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { Check, Copy, ExternalLink, GraduationCap, Plus, RefreshCw } from 'lucide-react'
import { getCohorts } from '../../api/cohorts'
import { getConsentDocument, getConsentTemplateDocument, getEnrollmentConsents, getPublishedConsentTemplates, rejectConsent, uploadConsentDocument, verifyConsent } from '../../api/consents'
import { createEnrollment, getEnrollmentReadiness, getStudentEnrollments } from '../../api/enrollments'
import { createManualPayment, createPaymentLink, getEnrollmentPayments, updatePaymentStatus } from '../../api/payments'
import { getProducts } from '../../api/products'
import { getLabEligibility } from '../../api/students'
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
  { type: 'programme_policies', label: 'Programme Policies & Code of Conduct' },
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
  const [templates, setTemplates] = useState([])
  const [readiness, setReadiness] = useState(null)
  const [templateError, setTemplateError] = useState('')
  const [rejectingConsentId, setRejectingConsentId] = useState('')
  const [rejectionReason, setRejectionReason] = useState('')

  async function refreshConsentState() {
    const [consentData, templateData, readinessData] = await Promise.all([
      getEnrollmentConsents(enrollment.id), getPublishedConsentTemplates(), getEnrollmentReadiness(enrollment.id),
    ])
    setConsents(consentData); setTemplates(templateData); setReadiness(readinessData); setTemplateError('')
    return readinessData
  }

  async function refreshPayments() {
    setPaymentLink(''); setPaymentStateKnown(false)
    const [rows, readinessData] = await Promise.all([getEnrollmentPayments(enrollment.id), getEnrollmentReadiness(enrollment.id), onRefreshEnrollments()])
    setPayments(rows); setReadiness(readinessData); setPaymentStateKnown(true)
  }
  async function handleRefreshPayments() {
    if (mutation) return
    setMutation('refresh'); setError(''); setSuccess('')
    try { await refreshPayments() } catch (e) { setError(e.message || 'Unable to refresh payments.') }
    finally { setMutation('') }
  }

  useEffect(() => {
    let current = true
    Promise.all([getEnrollmentConsents(enrollment.id), getEnrollmentPayments(enrollment.id), getPublishedConsentTemplates(), getEnrollmentReadiness(enrollment.id)])
      .then(([consentData, paymentData, templateData, readinessData]) => { if (current) { setConsents(consentData); setPayments(paymentData); setTemplates(templateData); setReadiness(readinessData); setPaymentStateKnown(true) } })
      .catch((requestError) => { if (current) { setError(requestError.message || 'Unable to load consent and payment details.'); setTemplateError('Published templates could not be loaded.') } })
      .finally(() => { if (current) setIsLoading(false) })
    return () => { current = false }
  }, [enrollment.id])

  const templateByType = new Map(templates.filter((template) => template.status === 'published').map((template) => [template.document_type, template]))
  const missingCount = readiness?.missing_types?.length ?? REQUIRED_CONSENTS.length
  const allConsentsComplete = readiness?.consent_complete === true
  const hasPaidPayment = payments.some((payment) => payment.status === 'paid')
  const isReadOnly = ['completed', 'withdrawn'].includes(enrollment.status)
  const canCollectPayment = paymentStateKnown && readiness?.payment_actions_allowed === true && !hasPaidPayment && !isReadOnly
  const pendingManual = payments.some(p => p.status === 'pending' && p.source === 'manual')
  const pendingGateway = payments.some(p => p.status === 'pending' && p.source === 'gateway_link')

  async function handleRecordConsent(event) {
    event.preventDefault()
    const template = templateByType.get(recordingType)
    if (mutation || isReadOnly || !recordingType || !documentFile || !template) return
    setError(''); setSuccess(''); setMutation(`consent:${recordingType}`)
    try {
      await uploadConsentDocument(enrollment.id, recordingType, template.id, documentFile)
      await refreshConsentState()
      setSuccess(`${REQUIRED_CONSENTS.find(({ type }) => type === recordingType)?.label} uploaded and pending verification.`)
      setRecordingType(''); setDocumentFile(null)
    } catch (requestError) { setError(({ 409: 'A current submission already exists. Refresh and review it.', 410: 'This consent workflow is retired. Refresh and use a published template.', 413: 'The PDF exceeds the upload limit.', 422: 'The PDF or template selection is invalid.' })[requestError.status] || requestError.message || 'Unable to record consent.') }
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
    } catch (requestError) { viewer?.close(); setError(requestError.status === 409 ? 'This legacy document must be reconciled before it can be opened.' : requestError.message || 'Unable to open the signed document.') }
    finally { setViewingConsentId('') }
  }

  async function handleViewTemplate(template) {
    const viewer = window.open('', '_blank'); if (viewer) viewer.opener = null
    try { const blob = await getConsentTemplateDocument(template.id); const url = URL.createObjectURL(blob); if (viewer) viewer.location.href = url; else throw new Error('The browser blocked the template viewer.'); window.setTimeout(() => URL.revokeObjectURL(url), 60000) }
    catch (requestError) { viewer?.close(); setError(requestError.message || 'Unable to open the consent template.') }
  }

  async function handleVerify(consent) {
    if (mutation || !window.confirm(`Verify this ${formatLabel(consent.document_type)} signed PDF? Verification records an internal review decision.`)) return
    setMutation(`verify:${consent.id}`); setError(''); setSuccess('')
    try { await verifyConsent(consent.id); const next = await refreshConsentState(); await onRefreshEnrollments(); setSuccess(next.enrollment_status === 'active' ? 'Consent verified. The paid enrollment is now Active.' : 'Consent verified.') }
    catch (requestError) { setError(requestError.status === 409 ? 'This consent was already reviewed. The latest state has been reloaded.' : requestError.message || 'Unable to verify consent.'); await refreshConsentState().catch(() => {}) }
    finally { setMutation('') }
  }

  async function handleReject(consent) {
    const reason = rejectionReason.trim()
    if (mutation || !reason) { setError('Enter a rejection reason before rejecting this consent.'); return }
    if (reason.length > 1000) { setError('Rejection reason must be 1,000 characters or fewer.'); return }
    if (!window.confirm('Reject this signed PDF? A corrected submission will create new history.')) return
    setMutation(`reject:${consent.id}`); setError(''); setSuccess('')
    try { await rejectConsent(consent.id, reason); await refreshConsentState(); setRejectingConsentId(''); setRejectionReason(''); setSuccess('Consent rejected. Upload a corrected signed PDF when ready.') }
    catch (requestError) { setError(requestError.status === 409 ? 'This consent was already reviewed. The latest state has been reloaded.' : requestError.message || 'Unable to reject consent.'); await refreshConsentState().catch(() => {}) }
    finally { setMutation('') }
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
        {templateError && <p className="workspace-note warning" role="alert">{templateError}</p>}
        {!templateError && templates.length === 0 && <p className="workspace-note warning" role="status">No published consent templates are available. Legally approved templates must be published before signed PDF uploads can begin.</p>}
        {readiness?.paid_awaiting_consent && <p className="workspace-note warning">Payment is recorded as paid. Enrollment is awaiting verified consent.</p>}
        {readiness?.consent_complete_awaiting_payment && <p className="workspace-note complete"><Check size={14} /> Consent is complete. Enrollment is awaiting payment.</p>}
        <div className="workspace-consent-list">{REQUIRED_CONSENTS.map(({ type, label }) => {
          const typeRecords = consents.filter((item) => item.document_type === type)
          const consent = typeRecords.find((item) => item.status !== 'superseded') || typeRecords[0]
          const history = typeRecords.filter((item) => item.id !== consent?.id)
          const template = templateByType.get(type)
          const compatibleLegacy = readiness?.compatible_legacy_types?.includes(type)
          const complete = readiness?.verified_types?.includes(type) || compatibleLegacy
          const state = compatibleLegacy ? 'Compatible legacy' : consent ? formatLabel(consent.status) : 'Missing'
          return <div className="workspace-consent-row" key={type}>
            <span className={complete ? 'consent-check signed' : 'consent-check'}>{complete ? <Check size={14} /> : '!'}</span>
            <div><strong>{label}</strong><span>{state}{consent ? ` · ${formatDate(consent.signed_at)}${consent.document_original_name ? ` · ${consent.document_original_name}` : ''}` : ''}</span><span>{template ? `${template.title} · Version ${template.version}` : 'No published template is available.'}</span>{consent?.rejection_reason && <span role="alert">Reason: {consent.rejection_reason}</span>}{compatibleLegacy && !consent?.has_stored_document && <span>Legacy evidence requires migration or review; no external link is opened.</span>}{history.length > 0 && <span>History: {history.map((item) => formatLabel(item.status)).join(', ')}</span>}</div>
            <div className="workspace-consent-actions">
              {template && <button type="button" onClick={() => handleViewTemplate(template)} disabled={Boolean(mutation)}>View template <ExternalLink size={12} /></button>}
              {consent?.has_stored_document && <button type="button" onClick={() => handleViewDocument(consent)} disabled={Boolean(viewingConsentId)}>{viewingConsentId === consent.id ? 'Opening...' : compatibleLegacy ? 'View reconciled evidence' : 'View signed PDF'} <ExternalLink size={12} /></button>}
              {consent?.status === 'pending_verification' && <><button type="button" onClick={() => handleVerify(consent)} disabled={Boolean(mutation)}>Verify</button><button type="button" onClick={() => { setRejectingConsentId(consent.id); setRejectionReason(''); setError('') }} disabled={Boolean(mutation)}>Reject</button></>}
              {!isReadOnly && (!consent || ['rejected', 'superseded'].includes(consent.status)) && <button type="button" onClick={() => { setRecordingType(type); setDocumentFile(null); setError('') }} disabled={Boolean(mutation) || !template}>{consent ? 'Upload correction' : 'Upload signed PDF'}</button>}
            </div>
            {rejectingConsentId === consent?.id && <div className="workspace-reject-form"><label><span>Rejection reason</span><textarea value={rejectionReason} maxLength={1000} onChange={(event) => setRejectionReason(event.target.value)} required /></label><span>{rejectionReason.length}/1000</span><button type="button" onClick={() => handleReject(consent)} disabled={Boolean(mutation) || !rejectionReason.trim()}>Confirm rejection</button><button type="button" onClick={() => { setRejectingConsentId(''); setRejectionReason('') }} disabled={Boolean(mutation)}>Cancel</button></div>}
          </div>
        })}</div>
        {!isReadOnly && recordingType && <form className="workspace-consent-form" onSubmit={handleRecordConsent}>
          <strong>Record {REQUIRED_CONSENTS.find(({ type }) => type === recordingType)?.label}</strong>
          <span>Template: {templateByType.get(recordingType)?.title} · Version {templateByType.get(recordingType)?.version}</span>
          <label><span>Select signed PDF</span><input type="file" accept="application/pdf,.pdf" onChange={(event) => setDocumentFile(event.target.files?.[0] || null)} disabled={Boolean(mutation)} required /><small>PDF only · Maximum 10 MiB</small></label>
          {documentFile && <span className="selected-consent-file">Selected: {documentFile.name}</span>}
          <div><button type="button" onClick={() => { setRecordingType(''); setDocumentFile(null) }} disabled={Boolean(mutation)}>Cancel</button><button type="submit" disabled={Boolean(mutation) || !documentFile}>{mutation.startsWith('consent:') ? 'Uploading...' : 'Upload / Record Consent'}</button></div>
        </form>}
      </section>

      <section className="workspace-payments">
        <div className="workspace-section-heading"><div><span>FINANCE</span><h4>Academy Course Payment</h4></div><button type="button" className="workspace-refresh-button" onClick={handleRefreshPayments} disabled={Boolean(mutation)}><RefreshCw size={14} className={mutation === 'refresh' ? 'is-spinning' : ''} aria-hidden="true" />{mutation === 'refresh' ? 'Refreshing…' : 'Refresh Payments'}</button></div>
        {!canCollectPayment && !hasPaidPayment && !isReadOnly && <p className="workspace-note warning">{readiness?.paid_awaiting_consent ? 'Payment is paid; enrollment awaits verified consent.' : `Payment actions remain disabled until verified consent is complete${readiness?.missing_types?.length ? `: ${readiness.missing_types.map(formatLabel).join(', ')}` : '.'}`}</p>}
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
  const [labEligibility, setLabEligibility] = useState(null)

  useEffect(() => {
    let current = true
    Promise.all([getStudentEnrollments(student.id), getProducts(), getCohorts(), getLabEligibility(student.id)])
      .then(([enrollmentData, productData, cohortData, eligibility]) => { if (current) { setEnrollments(enrollmentData); setProducts(productData); setCohorts(cohortData); setLabEligibility(eligibility) } })
      .catch((requestError) => { if (current) setLoadError(requestError.message || 'Unable to load enrollment information.') })
      .finally(() => { if (current) setIsLoading(false) })
    return () => { current = false }
  }, [student.id])

  const academyProducts = useMemo(() => products.filter((product) => product.type === 'academy' && product.is_active && product.billing_cycle === 'one_time' && product.duration_months > 0), [products])
  const labProducts = useMemo(() => products.filter((product) => product.type === 'lab' && product.is_active && product.billing_cycle === 'monthly' && Number(product.price) === 4999 && product.duration_months == null), [products])
  const enrollmentProducts = useMemo(() => [...academyProducts, ...labProducts], [academyProducts, labProducts])
  const selectedProduct = enrollmentProducts.find((product) => product.id === productId)
  const productNames = new Map(products.map((product) => [product.id, product.name]))
  const cohortNames = new Map(cohorts.map((cohort) => [cohort.id, `${cohort.name} · ${cohort.city}`]))

  async function refreshEnrollments() {
    const [rows, eligibility] = await Promise.all([getStudentEnrollments(student.id), getLabEligibility(student.id)])
    setEnrollments(rows); setLabEligibility(eligibility)
  }
  function resetForm() { setFormOpen(false); setProductId(''); setCohortId(''); setFormError('') }
  async function handleEnrollmentSubmit(event) {
    event.preventDefault()
    if (isSubmitting || !selectedProduct || (selectedProduct.type === 'academy' && !cohortId) || (selectedProduct.type === 'lab' && !labEligibility?.may_create_enrollment)) return
    setFormError(''); setSuccess(''); setIsSubmitting(true)
    try {
      const enrollment = await createEnrollment({ student_id: student.id, product_id: productId, cohort_id: selectedProduct.type === 'academy' ? cohortId : null })
      setEnrollments((current) => [enrollment, ...current]); resetForm()
      setLabEligibility(await getLabEligibility(student.id))
      setSuccess(`${productNames.get(enrollment.product_id) || 'Product'} enrollment created successfully. Status: Pending.`)
    } catch (requestError) { setFormError(requestError.message || 'Unable to enroll this student.') }
    finally { setIsSubmitting(false) }
  }

  return <section className="student-workspace-enrollments">
    <div className="workspace-heading"><div><span>ENROLLMENTS</span><h2>Academy & Lab</h2><p>Manage Academy admission and pending WOLVS Lab eligibility.</p></div>{!formOpen && !isLoading && !loadError && <button type="button" onClick={() => { setFormOpen(true); setSuccess('') }}><Plus size={16} /> Create Enrollment</button>}</div>
    {success && <div className="workspace-alert success" role="status">{success}</div>}
    {loadError && <div className="workspace-alert error" role="alert">{loadError}</div>}
    {formOpen && <form className="workspace-enrollment-form" onSubmit={handleEnrollmentSubmit}>
      <div><span>NEW ENROLLMENT</span><h3>Enroll in Academy or WOLVS Lab</h3></div>
      {formError && <div className="workspace-alert error" role="alert">{formError}</div>}
      <label><span>Product</span><select value={productId} onChange={(event) => { setProductId(event.target.value); setCohortId('') }} disabled={isSubmitting} required><option value="">Select a product</option>{enrollmentProducts.map((product) => <option key={product.id} value={product.id} disabled={product.type === 'lab' && !labEligibility?.may_create_enrollment}>{product.name}{product.type === 'lab' && !labEligibility?.may_create_enrollment ? ' — unavailable' : ''}</option>)}</select></label>
      {selectedProduct?.type === 'academy' && <label><span>Cohort</span><select value={cohortId} onChange={(event) => setCohortId(event.target.value)} disabled={isSubmitting} required><option value="">Select a cohort</option>{cohorts.map((cohort) => <option key={cohort.id} value={cohort.id}>{cohort.name} · {cohort.city} · {formatDate(cohort.start_date)}–{formatDate(cohort.end_date)}</option>)}</select></label>}
      {selectedProduct && <div className="workspace-product-summary"><strong>{formatMoney(selectedProduct.price)}</strong><span>{formatLabel(selectedProduct.billing_cycle)}{selectedProduct.duration_months ? ` · ${selectedProduct.duration_months} months` : ''}</span></div>}
      {labProducts.length > 0 && <p className={`workspace-note ${labEligibility?.may_create_enrollment ? 'complete' : 'warning'}`}>{labEligibility?.message || 'Lab eligibility is unavailable.'}</p>}
      {!enrollmentProducts.length && <p className="workspace-note warning">No supported active Academy or Lab products are available.</p>}
      {selectedProduct?.type === 'academy' && !cohorts.length && <p className="workspace-note warning">No cohorts are available.</p>}
      <div className="workspace-form-actions"><button type="button" onClick={resetForm} disabled={isSubmitting}>Cancel</button><button type="submit" disabled={isSubmitting || !selectedProduct || (selectedProduct.type === 'academy' && !cohortId) || (selectedProduct.type === 'lab' && !labEligibility?.may_create_enrollment)}>{isSubmitting ? 'Enrolling...' : 'Create Enrollment'}</button></div>
    </form>}
    {isLoading ? <div className="workspace-loading" role="status">Loading enrollments...</div> : !loadError && enrollments.length === 0 ? <div className="workspace-empty"><GraduationCap size={25} /><strong>No enrollments yet</strong><span>Create an Academy enrollment or verify eligibility for WOLVS Lab.</span></div> : !loadError && <div className="workspace-enrollment-list">{enrollments.map((enrollment) => { const product = products.find((item) => item.id === enrollment.product_id); const isLab = product?.type === 'lab'; return <article className="workspace-enrollment-card" key={enrollment.id}>
      <header><div><span>{isLab ? 'WOLVS LAB ENROLLMENT' : product?.type === 'academy' ? 'ACADEMY ENROLLMENT' : 'PRODUCT ENROLLMENT'}</span><h3>{productNames.get(enrollment.product_id) || 'Unknown product'}</h3></div><span className={`workspace-enrollment-status ${enrollment.status}`}>{formatLabel(enrollment.status)}</span></header>
      <dl><div><dt>Cohort</dt><dd>{enrollment.cohort_id ? cohortNames.get(enrollment.cohort_id) || 'Unknown cohort' : 'No cohort'}</dd></div><div><dt>Fee</dt><dd>{formatMoney(enrollment.fee_amount)}</dd></div><div><dt>Enrolled</dt><dd>{formatDate(enrollment.enrolled_at)}</dd></div></dl>
      {product?.type === 'academy' && <p><Link to={`/admin/enrollments/${enrollment.id}/evaluation`}>Manage Evaluation</Link></p>}
      {isLab ? <p className="workspace-note warning">Pending membership only. Lab-specific terms, billing, payment, subscription, and activation await Batch 4B configuration.</p> : <EnrollmentOperations enrollment={enrollment} onRefreshEnrollments={refreshEnrollments} />}
    </article> })}</div>}
  </section>
}
