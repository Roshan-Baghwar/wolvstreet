import { useEffect, useMemo, useState } from 'react'
import { Check, Copy, ExternalLink, GraduationCap, Plus, RefreshCw } from 'lucide-react'
import { getCohorts } from '../../api/cohorts'
import { getConsentDocument, getConsentTemplateDocument, getEnrollmentConsents, getPublishedConsentTemplates, rejectConsent, uploadConsentDocument, verifyConsent } from '../../api/consents'
import { completeAcademyEnrollment, createEnrollment, getAcademyLifecycle, getEnrollmentReadiness, getStudentEnrollments, reconcileAcademyLegacyTerm, reconcileAcademyLifecycle, withdrawAcademyEnrollment } from '../../api/enrollments'
import { createManualPayment, createPaymentLink, getEnrollmentPayments, updatePaymentStatus } from '../../api/payments'
import { getProducts } from '../../api/products'
import { getLabEligibility } from '../../api/students'
import { createInitialLabOrder, createLabPaymentLink, createLabRenewalOrder, getLabMembership, reconcileLabMemberships, recordLabManualSettlement, scheduleLabCancellation, undoLabCancellation } from '../../api/labMemberships'
import { createAcademyBillingLink, createAcademyBillingOrder, getAcademyBilling, settleAcademyBillingManually } from '../../api/academyBilling'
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

const LAB_REQUIRED_CONSENTS = [
  { type: 'lab_membership_agreement', label: 'Lab Membership Agreement' },
  { type: 'lab_risk_acknowledgement', label: 'Lab Risk & Third-Party Provider Acknowledgement' },
]

function AcademyTermPanel({ enrollment, onRefreshEnrollments }) {
  const [detail, setDetail] = useState(null)
  const [mutation, setMutation] = useState('')
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [withdrawalOpen, setWithdrawalOpen] = useState(false)
  const [reason, setReason] = useState('')
  const [legacyDates, setLegacyDates] = useState({ start: '', end: '', reason: '' })

  async function refresh() {
    const next = await getAcademyLifecycle(enrollment.id)
    setDetail(next)
    await onRefreshEnrollments()
    return next
  }
  useEffect(() => {
    let current = true
    getAcademyLifecycle(enrollment.id).then((next) => { if (current) setDetail(next) }).catch((requestError) => { if (current) setError(requestError.message || 'Unable to load Academy course term.') })
    return () => { current = false }
  }, [enrollment.id])
  async function act(key, action, message) {
    if (mutation) return
    setMutation(key); setError(''); setSuccess('')
    try { await action(); await refresh(); setSuccess(message); return true }
    catch (requestError) { setError(requestError.message || 'Unable to update Academy course lifecycle.'); await getAcademyLifecycle(enrollment.id).then(setDetail).catch(() => {}); return false }
    finally { setMutation('') }
  }
  if (!detail && !error) return <section className="workspace-course-term"><div className="workspace-loading" role="status">Loading Academy course term...</div></section>
  const term = detail?.term
  const mayWithdraw = ['pending', 'active'].includes(detail?.enrollment_status)
  return <section className="workspace-course-term" aria-busy={Boolean(mutation)}>
    <div className="workspace-section-heading"><div><span>ACADEMY COURSE</span><h4>Course term</h4></div><button type="button" className="workspace-refresh-button" onClick={() => act('refresh', refresh, 'Course term refreshed.')} disabled={Boolean(mutation)}><RefreshCw size={14} className={mutation === 'refresh' ? 'is-spinning' : ''} /> Refresh</button></div>
    {error && <div className="workspace-alert error" role="alert">{error}</div>}
    {success && <div className="workspace-alert success" role="status">{success}</div>}
    {detail && <>
      <dl><div><dt>Lifecycle</dt><dd>{formatLabel(detail.state)}</dd></div><div><dt>Activation readiness</dt><dd>{formatLabel(detail.activation_state)}</dd></div><div><dt>Term source</dt><dd>{term ? formatLabel(term.source) : 'Not established'}</dd></div><div><dt>Course start</dt><dd>{term ? formatDate(term.scheduled_start) : '--'}</dd></div><div><dt>Course end</dt><dd>{term ? formatDate(term.scheduled_end) : '--'}</dd></div><div><dt>Activated</dt><dd>{term ? formatDate(term.activated_at) : '--'}</dd></div><div><dt>Time remaining</dt><dd>{detail.remaining_seconds == null ? '--' : `${Math.ceil(detail.remaining_seconds / 86400)} days`}</dd></div><div><dt>Lab eligibility</dt><dd>{detail.lab_eligibility_satisfied ? 'Satisfied' : 'Not yet satisfied'}</dd></div><div><dt>Legacy reconciliation</dt><dd>{formatLabel(detail.legacy_reconciliation_state)}</dd></div></dl>
      {detail.blockers.length > 0 && <p className="workspace-note warning">Blockers: {detail.blockers.map(formatLabel).join(', ')}</p>}
      {term?.completed_at && <p className="workspace-note complete"><Check size={14} /> Administratively completed {formatDate(term.completed_at)} after the scheduled course term.</p>}
      {term?.withdrawn_at && <p className="workspace-note warning">Withdrawn {formatDate(term.withdrawn_at)} · {term.withdrawal_reason}</p>}
      <div className="workspace-payment-actions">
        {detail.completion_due && <button type="button" onClick={() => act('complete', () => completeAcademyEnrollment(enrollment.id), 'Academy course marked completed.')} disabled={Boolean(mutation)}>{mutation === 'complete' ? 'Completing…' : 'Complete course'}</button>}
        {mayWithdraw && <button type="button" onClick={() => { setWithdrawalOpen(true); setError('') }} disabled={Boolean(mutation)}>Withdraw enrollment</button>}
        <button type="button" onClick={() => act('reconcile', () => reconcileAcademyLifecycle(enrollment.id, true), 'Academy lifecycle reconciliation completed.')} disabled={Boolean(mutation)}>Reconcile status</button>
      </div>
      {withdrawalOpen && <form className="workspace-withdraw-form" onSubmit={async (event) => { event.preventDefault(); if (await act('withdraw', () => withdrawAcademyEnrollment(enrollment.id, reason.trim()), 'Academy enrollment withdrawn.')) { setWithdrawalOpen(false); setReason('') } }}><label><span>Withdrawal reason</span><textarea autoFocus value={reason} maxLength={500} onChange={(event) => setReason(event.target.value)} required /></label><span>{reason.length}/500</span><div><button type="button" onClick={() => { setWithdrawalOpen(false); setReason('') }} disabled={Boolean(mutation)}>Cancel</button><button type="submit" disabled={Boolean(mutation) || !reason.trim()}>{mutation === 'withdraw' ? 'Withdrawing…' : 'Confirm withdrawal'}</button></div></form>}
      {detail.legacy_reconciliation_state === 'required' && <form className="workspace-withdraw-form" onSubmit={(event) => { event.preventDefault(); act('legacy-term', () => reconcileAcademyLegacyTerm(enrollment.id, legacyDates.start, legacyDates.end, legacyDates.reason.trim()), 'Legacy Academy term reconciled.') }}><p className="workspace-note warning">Supply verified historical dates only. The end must be exactly three calendar months after the start.</p><label><span>Verified course start (UTC)</span><input type="datetime-local" value={legacyDates.start} onChange={(event) => setLegacyDates((value) => ({ ...value, start: event.target.value }))} required /></label><label><span>Verified course end (UTC)</span><input type="datetime-local" value={legacyDates.end} onChange={(event) => setLegacyDates((value) => ({ ...value, end: event.target.value }))} required /></label><label><span>Reconciliation reason</span><textarea value={legacyDates.reason} maxLength={1000} onChange={(event) => setLegacyDates((value) => ({ ...value, reason: event.target.value }))} required /></label><button type="submit" disabled={Boolean(mutation) || !legacyDates.start || !legacyDates.end || !legacyDates.reason.trim()}>{mutation === 'legacy-term' ? 'Saving…' : 'Save verified legacy term'}</button></form>}
      <p className="workspace-note">Course completion records the administrative term end only. It does not infer certification, attendance compliance, trading performance, evaluation success, payout, or reward eligibility.</p>
    </>}
  </section>
}

function LabBillingPanel({ enrollment, onRefreshEnrollments }) {
  const [detail, setDetail] = useState(null)
  const [mutation, setMutation] = useState('')
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [reference, setReference] = useState('')
  const [paymentLink, setPaymentLink] = useState('')

  async function refresh() {
    const next = await getLabMembership(enrollment.id)
    setDetail(next)
    await onRefreshEnrollments()
    return next
  }
  useEffect(() => {
    let current = true
    getLabMembership(enrollment.id).then((next) => { if (current) setDetail(next) }).catch((requestError) => { if (current) setError(requestError.message || 'Unable to load Lab membership.') })
    return () => { current = false }
  }, [enrollment.id])

  async function act(key, action, message) {
    if (mutation) return
    setMutation(key); setError(''); setSuccess(''); setPaymentLink('')
    try { const result = await action(); await refresh(); setSuccess(message); return result }
    catch (requestError) { setError(requestError.message || 'Unable to update Lab membership.'); await getLabMembership(enrollment.id).then(setDetail).catch(() => {}) }
    finally { setMutation('') }
  }

  if (!detail && !error) return <section className="workspace-payments"><div className="workspace-loading" role="status">Loading Lab membership...</div></section>
  const pendingOrder = detail?.orders?.find((order) => order.status === 'pending')
  const canCreateInitial = detail?.state === 'consent_complete_awaiting_initial_order'
  const canRenew = detail?.state === 'active' && !detail?.subscription?.cancel_at_period_end
  const canCancel = ['active', 'renewal_pending'].includes(detail?.state) && !detail?.subscription?.cancel_at_period_end
  return <section className="workspace-payments" aria-busy={Boolean(mutation)}>
    <div className="workspace-section-heading"><div><span>LAB MEMBERSHIP</span><h4>Billing & paid access</h4></div><button type="button" className="workspace-refresh-button" onClick={() => act('refresh', refresh, 'Membership status refreshed.')} disabled={Boolean(mutation)}><RefreshCw size={14} className={mutation === 'refresh' ? 'is-spinning' : ''} /> Refresh</button></div>
    {error && <div className="workspace-alert error" role="alert">{error}</div>}
    {success && <div className="workspace-alert success" role="status">{success}</div>}
    {detail && <>
      <dl><div><dt>Membership state</dt><dd>{formatLabel(detail.state)}</dd></div><div><dt>Access</dt><dd>{detail.access_active ? 'Active paid period' : 'No active paid period'}</dd></div><div><dt>Eligibility</dt><dd>{detail.eligibility.message}</dd></div><div><dt>Consent</dt><dd>{detail.consent.complete ? 'Verified' : `${detail.consent.missing_types.length} missing`}</dd></div></dl>
      {detail.subscription?.current_period_start && <p className="workspace-note complete"><Check size={14} /> Current period: {formatDate(detail.subscription.current_period_start)} – {formatDate(detail.subscription.current_period_end)}. Access ends at the exact end timestamp.</p>}
      {detail.subscription?.cancel_at_period_end && <p className="workspace-note warning">Cancellation is scheduled at the end of the final paid period. Current access continues.</p>}
      {detail.blockers.length > 0 && <p className="workspace-note warning">Blockers: {detail.blockers.map(formatLabel).join(', ')}</p>}
      <div className="workspace-payment-history">{detail.orders.length === 0 ? <p>No Lab billing orders recorded.</p> : detail.orders.map((order) => <article key={order.id}><div><strong>{formatMoney(order.amount)} <small>{order.currency}</small></strong><span className={`workspace-payment-status ${order.status}`}>{formatLabel(order.status)}</span></div><p>{formatLabel(order.purpose)}{order.service_period_start ? ` · ${formatDate(order.service_period_start)}–${formatDate(order.service_period_end)}` : ''}</p>{order.payment && <p>{formatLabel(order.payment.source)} · {formatLabel(order.payment.status)}{order.payment.gateway_ref ? ` · ${order.payment.gateway_ref}` : ''}</p>}{order.reconciliation_reason && <p className="workspace-note warning">Reconciliation required: {formatLabel(order.reconciliation_reason)}</p>}</article>)}</div>
      {pendingOrder && <div className="workspace-mark-paid"><label>Verified payment reference<input value={reference} onChange={(event) => setReference(event.target.value)} minLength={3} maxLength={200} placeholder="Receipt / UTR / reference" disabled={Boolean(mutation)} /></label><button type="button" onClick={() => act('manual', () => recordLabManualSettlement(pendingOrder.id, '4999.00', reference.trim()), 'Lab payment settled and membership refreshed.')} disabled={Boolean(mutation) || reference.trim().length < 3}>{mutation === 'manual' ? 'Recording…' : 'Record manual payment'}</button><button type="button" onClick={async () => { const link = await act('link', () => createLabPaymentLink(pendingOrder.id), 'Lab payment link created or retrieved.'); if (link) setPaymentLink(link.payment_link_url) }} disabled={Boolean(mutation)}>{mutation === 'link' ? 'Creating…' : pendingOrder.provider_link_id ? 'Retrieve payment link' : 'Create payment link'}</button></div>}
      {paymentLink && <div className="workspace-payment-link"><a href={paymentLink} target="_blank" rel="noreferrer">Open Lab Payment Link <ExternalLink size={13} /></a></div>}
      <div className="workspace-payment-actions">
        {canCreateInitial && <button type="button" onClick={() => act('initial', () => createInitialLabOrder(enrollment.id), 'Initial Lab billing order created.')} disabled={Boolean(mutation)}>{mutation === 'initial' ? 'Creating…' : 'Create initial order'}</button>}
        {canRenew && <button type="button" onClick={() => act('renewal', () => createLabRenewalOrder(enrollment.id), 'Renewal billing order created.')} disabled={Boolean(mutation)}>{mutation === 'renewal' ? 'Creating…' : 'Create renewal order'}</button>}
        {canCancel && <button type="button" onClick={() => act('cancel', () => scheduleLabCancellation(detail.subscription.id), 'Cancellation scheduled at period end.')} disabled={Boolean(mutation)}>Schedule cancellation</button>}
        {detail.subscription?.cancel_at_period_end && detail.access_active && <button type="button" onClick={() => act('undo-cancel', () => undoLabCancellation(detail.subscription.id), 'Scheduled cancellation reversed.')} disabled={Boolean(mutation)}>Undo cancellation</button>}
        {detail.subscription && <button type="button" onClick={() => act('reconcile', () => reconcileLabMemberships(true), 'Expiry reconciliation completed.')} disabled={Boolean(mutation)}>Reconcile status</button>}
      </div>
      <p className="workspace-note">No automatic charge, proration, trial, discount, refund, tax invoice, or provider payout handling is performed.</p>
    </>}
  </section>
}

function AcademyBillingPanel({ enrollment, onRefreshEnrollments }) {
  const [detail, setDetail] = useState(null)
  const [mutation, setMutation] = useState('')
  const [reference, setReference] = useState('')
  const [paymentLink, setPaymentLink] = useState('')
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  async function refresh() { const next = await getAcademyBilling(enrollment.id); setDetail(next); await onRefreshEnrollments(); return next }
  useEffect(() => { let current = true; getAcademyBilling(enrollment.id).then(value => { if (current) setDetail(value) }).catch(e => { if (current) setError(e.message || 'Unable to load Academy billing.') }); return () => { current = false } }, [enrollment.id])
  async function act(key, action, message) {
    if (mutation) return null
    setMutation(key); setError(''); setSuccess(''); setPaymentLink('')
    try { const result = await action(); await refresh(); setSuccess(message); return result }
    catch (e) { setError(e.message || 'Unable to update Academy billing.'); await getAcademyBilling(enrollment.id).then(setDetail).catch(() => {}); return null }
    finally { setMutation('') }
  }
  if (!detail && !error) return <section className="workspace-payments"><div className="workspace-loading" role="status">Loading Academy billing…</div></section>
  const order = detail?.order
  const pending = order?.status === 'pending'
  return <section className="workspace-payments" aria-busy={Boolean(mutation)}>
    <div className="workspace-section-heading"><div><span>FINANCE</span><h4>Academy Course Fee</h4></div><button type="button" className="workspace-refresh-button" onClick={() => act('refresh', () => getAcademyBilling(enrollment.id), 'Academy billing refreshed.')} disabled={Boolean(mutation)}><RefreshCw size={14} className={mutation === 'refresh' ? 'is-spinning' : ''} /> Refresh</button></div>
    {error && <p className="workspace-note warning" role="alert">{error}</p>}{success && <p className="workspace-note complete" role="status">{success}</p>}
    {detail && <><p><strong>{formatMoney(detail.course_fee)} INR</strong> · one-time full course fee</p><p>Enrollment: {formatLabel(detail.enrollment_status)} · Consent: {detail.consent_complete ? 'Complete' : 'Incomplete'} · Activation: {formatLabel(detail.lifecycle_activation_state)}</p>
      {detail.blockers.length > 0 && <p className="workspace-note warning">Blockers: {detail.blockers.map(formatLabel).join(', ')}</p>}
      <div className="workspace-payment-history">{!order ? <p>No Academy billing order recorded.</p> : <article><div><strong>{formatMoney(order.amount)} <small>{order.currency}</small></strong><span className={`workspace-payment-status ${order.status}`}>{formatLabel(order.status)}</span></div><p>{formatLabel(order.purpose)}</p>{order.payment && <p>{formatLabel(order.payment.source)} · {formatLabel(order.payment.status)}{order.payment.gateway_ref ? ` · ${order.payment.gateway_ref}` : ''}{order.payment.paid_at ? ` · Paid ${formatDate(order.payment.paid_at)}` : ''}</p>}{order.reconciliation_reason && <p className="workspace-note warning">Reconciliation: {formatLabel(order.reconciliation_reason)}</p>}</article>}</div>
      {!order && detail.payment_ready && <button type="button" onClick={() => act('order', () => createAcademyBillingOrder(enrollment.id), 'Academy course-fee order created.')} disabled={Boolean(mutation)}>{mutation === 'order' ? 'Creating…' : 'Create course-fee order'}</button>}
      {pending && <div className="workspace-mark-paid"><label>Verified payment reference<input value={reference} onChange={e => setReference(e.target.value)} minLength={3} maxLength={200} placeholder="Receipt / UTR / reference" disabled={Boolean(mutation)} /></label><button type="button" onClick={() => act('manual', () => settleAcademyBillingManually(order.id, reference.trim()), 'Academy payment settled and lifecycle refreshed.')} disabled={Boolean(mutation) || reference.trim().length < 3}>{mutation === 'manual' ? 'Recording…' : 'Record manual payment'}</button><button type="button" onClick={async () => { const link = await act('link', () => createAcademyBillingLink(order.id), 'Academy payment link created or retrieved.'); if (link) setPaymentLink(link.payment_link_url) }} disabled={Boolean(mutation)}>{mutation === 'link' ? 'Creating…' : order.provider_link_id ? 'Retrieve payment link' : 'Create payment link'}</button></div>}
      {paymentLink && <div className="workspace-payment-link"><a href={paymentLink} target="_blank" rel="noreferrer">Open Academy Payment Link <ExternalLink size={13} /></a><button type="button" onClick={() => navigator.clipboard.writeText(paymentLink)}><Copy size={13} /> Copy Link</button></div>}
      <p className="workspace-note">Billing orders classify the full course fee. They never create Lab service periods, evaluation records, rewards, invoices, or refunds.</p>
    </>}
  </section>
}

function EnrollmentOperations({ enrollment, productType = 'academy', onRefreshEnrollments }) {
  const isLab = productType === 'lab'
  const requiredConsents = isLab ? LAB_REQUIRED_CONSENTS : REQUIRED_CONSENTS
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
  const missingCount = readiness?.missing_types?.length ?? requiredConsents.length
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
      setSuccess(`${requiredConsents.find(({ type }) => type === recordingType)?.label} uploaded and pending verification.`)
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
    {!isLab && <AcademyTermPanel enrollment={enrollment} onRefreshEnrollments={onRefreshEnrollments} />}
    <div className="operations-grid">
      <section className="workspace-consents">
        <div className="workspace-section-heading"><div><span>REQUIREMENTS</span><h4>Legal Consents</h4></div><strong className={allConsentsComplete ? 'ready' : ''}>{allConsentsComplete ? 'Complete' : `${missingCount} missing`}</strong></div>
        {templateError && <p className="workspace-note warning" role="alert">{templateError}</p>}
        {!templateError && templates.length === 0 && <p className="workspace-note warning" role="status">No published consent templates are available. Legally approved templates must be published before signed PDF uploads can begin.</p>}
        {readiness?.paid_awaiting_consent && <p className="workspace-note warning">Payment is recorded as paid. Enrollment is awaiting verified consent.</p>}
        {readiness?.consent_complete_awaiting_payment && <p className="workspace-note complete"><Check size={14} /> Consent is complete. Enrollment is awaiting payment.</p>}
        <div className="workspace-consent-list">{requiredConsents.map(({ type, label }) => {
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
          <strong>Record {requiredConsents.find(({ type }) => type === recordingType)?.label}</strong>
          <span>Template: {templateByType.get(recordingType)?.title} · Version {templateByType.get(recordingType)?.version}</span>
          <label><span>Select signed PDF</span><input type="file" accept="application/pdf,.pdf" onChange={(event) => setDocumentFile(event.target.files?.[0] || null)} disabled={Boolean(mutation)} required /><small>PDF only · Maximum 10 MiB</small></label>
          {documentFile && <span className="selected-consent-file">Selected: {documentFile.name}</span>}
          <div><button type="button" onClick={() => { setRecordingType(''); setDocumentFile(null) }} disabled={Boolean(mutation)}>Cancel</button><button type="submit" disabled={Boolean(mutation) || !documentFile}>{mutation.startsWith('consent:') ? 'Uploading...' : 'Upload / Record Consent'}</button></div>
        </form>}
      </section>

      {isLab ? <LabBillingPanel enrollment={enrollment} onRefreshEnrollments={onRefreshEnrollments} /> : productType === 'academy' ? <AcademyBillingPanel enrollment={enrollment} onRefreshEnrollments={onRefreshEnrollments} /> : null}
      {!isLab && productType !== 'academy' && <section className="workspace-payments">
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
      </section>}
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
      <EnrollmentOperations enrollment={enrollment} productType={product?.type} onRefreshEnrollments={refreshEnrollments} />
    </article> })}</div>}
  </section>
}
