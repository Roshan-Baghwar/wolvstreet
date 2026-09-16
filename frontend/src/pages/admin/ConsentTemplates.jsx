import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { AlertTriangle, Check, Download, Plus, RefreshCw, ShieldAlert, X } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import Modal from '../../components/Modal'
import {
  createConsentTemplate, getConsentTemplateDocument, listConsentTemplates,
  publishConsentTemplate, retireConsentTemplate,
} from '../../api/consents'
import { downloadBlob } from '../../utils/download'
import './ConsentTemplates.css'

const MAX_TEMPLATE_BYTES = 10 * 1024 * 1024
const ACADEMY_TYPES = [
  { value: 'enrollment_agreement', label: 'Enrollment Agreement' },
  { value: 'risk_disclosure', label: 'Risk Disclosure' },
  { value: 'programme_policies', label: 'Programme Policies & Code of Conduct' },
]
const LAB_TYPES = [
  { value: 'lab_membership_agreement', label: 'Lab Membership Agreement' },
  { value: 'lab_risk_acknowledgement', label: 'Lab Risk Acknowledgement' },
]
const HISTORICAL_TYPES = [{ value: 'evaluation_terms', label: 'Evaluation Terms', historical: true }]
const CURRENT_TYPES = [...ACADEMY_TYPES, ...LAB_TYPES]
const LABELS = new Map([...CURRENT_TYPES, ...HISTORICAL_TYPES].map((item) => [item.value, item.label]))
const SECURITY_LABELS = {
  quarantined: 'Scanning / quarantined', clean: 'Security cleared', rejected: 'Rejected',
  scan_error: 'Scanner error', legacy_unscanned: 'Legacy unscanned', structural_only: 'Structural checks only',
  checksum_mismatch: 'Checksum mismatch',
}

function formatDate(value) {
  if (!value) return 'Not recorded'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? 'Not recorded' : new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short' }).format(date)
}

function adminReference(value) {
  return value ? `Admin ${value.slice(0, 8)}…` : 'Not recorded'
}

function TemplateHistory({ definition, templates, mutation, onAction }) {
  const versions = templates.filter((item) => item.document_type === definition.value)
  const published = versions.find((item) => item.status === 'published' && item.security_status === 'clean')
  return <article className="consent-template-card" aria-labelledby={`template-${definition.value}`}>
    <header>
      <div><h3 id={`template-${definition.value}`}>{definition.label}</h3><code>{definition.value}</code></div>
      <span className={`template-readiness ${definition.historical ? 'historical' : published ? 'ready' : 'missing'}`}>{definition.historical ? 'Historical only' : published ? <><Check size={14} /> Published</> : <><AlertTriangle size={14} /> Missing</>}</span>
    </header>
    {versions.length === 0 ? <div className="template-empty"><p>No versions have been created.</p><span>New signed submissions remain blocked until an approved draft is published.</span></div> : <div className="template-table-scroll" tabIndex="0" aria-label={`${definition.label} version history`}><table><colgroup><col className="template-col-version" /><col className="template-col-status" /><col className="template-col-security" /><col className="template-col-effective" /><col className="template-col-history" /><col className="template-col-actions" /></colgroup>
      <thead><tr><th scope="col">Version</th><th scope="col">Status</th><th scope="col">Security</th><th scope="col">Effective</th><th scope="col">Lifecycle history</th><th scope="col">Actions</th></tr></thead>
      <tbody>{versions.map((template) => <tr key={template.id}>
        <td data-label="Version"><strong>{template.version}</strong><span>{template.title}</span><small>{template.original_name || 'Stored PDF'}</small></td>
        <td data-label="Status"><span className={`template-status ${template.status}`}>{template.status}</span></td>
        <td data-label="Security"><span className={`template-security ${template.security_status}`}>{SECURITY_LABELS[template.security_status] || 'Unknown'}</span>{template.security_reason && <small>{template.security_reason}</small>}{template.security_checked_at && <small>Checked {formatDate(template.security_checked_at)}</small>}</td>
        <td data-label="Effective">{template.effective_date ? formatDate(template.effective_date) : 'Not set'}</td>
          <td data-label="Lifecycle history"><details><summary>{template.status === 'published' ? 'Current published version' : 'View lifecycle history'}</summary><div className="template-history-details"><span>Created {formatDate(template.created_at)}</span><small>{adminReference(template.created_by_admin_id)}</small>{template.published_at && <><span>Published {formatDate(template.published_at)}</span><small>{adminReference(template.published_by_admin_id)}</small></>}{template.retired_at && <><span>Retired {formatDate(template.retired_at)}</span><small>{adminReference(template.retired_by_admin_id)}</small></>}</div></details></td>
        <td data-label="Actions"><div className="template-actions">
          {template.size_bytes && template.original_name ? <button type="button" onClick={() => onAction('download', template)} disabled={Boolean(mutation) || template.security_status !== 'clean'} title={template.security_status === 'clean' ? undefined : 'Download is available only after security clearance.'}><Download size={14} /> {mutation === `download:${template.id}` ? 'Downloading…' : 'Download'}</button> : <span className="template-artifact-unavailable">Artifact unavailable</span>}
          {template.status === 'draft' && template.document_type !== 'evaluation_terms' && <button type="button" className="primary" onClick={() => onAction('publish', template)} disabled={Boolean(mutation) || template.security_status !== 'clean'} title={template.security_status === 'clean' ? undefined : 'Publish is available only after security clearance.'}>Publish</button>}
          {template.status === 'published' && template.document_type !== 'evaluation_terms' && <button type="button" className="danger" onClick={() => onAction('retire', template)} disabled={Boolean(mutation)}>Retire</button>}
        </div></td>
      </tr>)}</tbody>
    </table></div>}
  </article>
}

function ConfirmationDialog({ action, currentPublished, busy, onClose, onConfirm }) {
  const publishing = action.kind === 'publish'
  const template = action.template
  return <Modal onClose={onClose} busy={busy} aria-labelledby="template-confirm-title" className="template-modal">
    <section className="template-confirm-dialog">
      <header><div><span>TEMPLATE LIFECYCLE</span><h2 id="template-confirm-title">{publishing ? 'Publish this version?' : 'Retire this version?'}</h2></div><button type="button" onClick={onClose} disabled={busy} aria-label="Close confirmation"><X size={19} /></button></header>
      <div className="template-confirm-body">
        <dl><div><dt>Document</dt><dd>{LABELS.get(template.document_type)}</dd></div><div><dt>Version</dt><dd>{template.version}</dd></div><div><dt>Effective date</dt><dd>{template.effective_date ? formatDate(template.effective_date) : 'Not set'}</dd></div>{publishing && <div><dt>Currently published</dt><dd>{currentPublished ? currentPublished.version : 'None'}</dd></div>}</dl>
        {publishing ? <p><ShieldAlert size={17} /> New signed submissions will bind to this version. {currentPublished ? `Version ${currentPublished.version} will be retired automatically.` : 'This will make signed uploads available for this document type.'} Historical verified consents remain linked to their original version.</p> : <p><AlertTriangle size={17} /> This is the only published version for this required document type. Retiring it will block new signed submissions until another approved draft is published. Historical versions and consents remain preserved.</p>}
      </div>
      <footer><button type="button" onClick={onClose} disabled={busy}>Cancel</button><button type="button" className={publishing ? 'primary' : 'danger'} onClick={onConfirm} disabled={busy} autoFocus>{busy ? 'Updating…' : publishing ? 'Publish version' : 'Retire version'}</button></footer>
    </section>
  </Modal>
}

export default function ConsentTemplates() {
  const [searchParams] = useSearchParams()
  const returnTo = searchParams.get('returnTo')
  const safeReturnTo = returnTo?.startsWith('/admin/') ? returnTo : ''
  const [templates, setTemplates] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [mutation, setMutation] = useState('')
  const [confirmation, setConfirmation] = useState(null)
  const [form, setForm] = useState({ documentType: '', title: '', version: '', effectiveDate: '', document: null })
  const [formError, setFormError] = useState('')
  const fileRef = useRef(null)

  const load = useCallback(async ({ preserveError = false } = {}) => {
    setIsLoading(true)
    if (!preserveError) setError('')
    try {
      const collected = []
      for (let offset = 0; ; offset += 200) {
        const page = await listConsentTemplates({ limit: 200, offset })
        collected.push(...page)
        if (page.length < 200) break
      }
      setTemplates(collected)
    } catch (requestError) { setError(requestError.message || 'Unable to load consent templates.') }
    finally { setIsLoading(false) }
  }, [])
  useEffect(() => { load() }, [load])

  const publishedTypes = useMemo(() => new Set(templates.filter((item) => item.status === 'published' && item.security_status === 'clean').map((item) => item.document_type)), [templates])
  const missing = CURRENT_TYPES.filter((item) => !publishedTypes.has(item.value))
  const academyReady = ACADEMY_TYPES.every((item) => publishedTypes.has(item.value))
  const labReady = LAB_TYPES.every((item) => publishedTypes.has(item.value))

  async function createDraft(event) {
    event.preventDefault()
    if (mutation) return
    setFormError(''); setSuccess('')
    if (!CURRENT_TYPES.some((item) => item.value === form.documentType)) return setFormError('Select a current Academy or Lab document type.')
    if (!form.title.trim()) return setFormError('Enter a human-readable title.')
    if (!form.version.trim()) return setFormError('Enter a version identifier.')
    if (!form.document) return setFormError('Choose the approved-for-review PDF file.')
    if (!form.document.name.toLowerCase().endsWith('.pdf') || form.document.type !== 'application/pdf') return setFormError('Choose a PDF file with the application/pdf media type.')
    if (form.document.size > MAX_TEMPLATE_BYTES) return setFormError('The PDF must be 10 MB or smaller.')
    setMutation('create')
    try {
      const created = await createConsentTemplate({ ...form, title: form.title.trim(), version: form.version.trim() })
      await load()
      setForm({ documentType: '', title: '', version: '', effectiveDate: '', document: null })
      if (fileRef.current) fileRef.current.value = ''
      setSuccess(created.security_status === 'clean' ? 'Draft created and security cleared. Legal approval still occurs outside this software before publication.' : `Draft preserved with security status: ${SECURITY_LABELS[created.security_status] || created.security_status}. It cannot be published or downloaded.`)
    } catch (requestError) { setFormError(requestError.reasonCode ? `${requestError.message} (${requestError.reasonCode})` : requestError.message || 'Unable to create the draft.') }
    finally { setMutation('') }
  }

  async function handleAction(kind, template) {
    if (mutation) return
    if (kind !== 'download') { setConfirmation({ kind, template }); return }
    setMutation(`download:${template.id}`); setError(''); setSuccess('')
    try {
      const blob = await getConsentTemplateDocument(template.id)
      downloadBlob(blob, template.original_name || `${template.document_type}-${template.version}.pdf`)
      setSuccess(`${LABELS.get(template.document_type) || 'Template'} version ${template.version} downloaded.`)
    } catch (requestError) { setError(requestError.reasonCode ? `${requestError.message} (${requestError.reasonCode})` : requestError.message || 'Unable to download the template.') }
    finally { setMutation('') }
  }

  async function confirmLifecycle() {
    if (!confirmation || mutation) return
    const { kind, template } = confirmation
    setMutation(`${kind}:${template.id}`); setError(''); setSuccess('')
    try {
      if (kind === 'publish') {
        const current = templates.find((item) => item.document_type === template.document_type && item.status === 'published')
        await publishConsentTemplate(template.id, current?.id || 'none')
      }
      else await retireConsentTemplate(template.id)
      setConfirmation(null)
      await load()
      setSuccess(kind === 'publish' ? `${LABELS.get(template.document_type)} version ${template.version} published.` : `${LABELS.get(template.document_type)} version ${template.version} retired. New signed submissions are blocked until a replacement is published.`)
    } catch (requestError) {
      setError(requestError.reasonCode ? `${requestError.message} (${requestError.reasonCode})` : requestError.message || `Unable to ${kind} the template.`)
      setConfirmation(null)
      await load({ preserveError: true })
    } finally { setMutation('') }
  }

  return <div className="consent-templates-page" aria-busy={isLoading || Boolean(mutation)}>
    <header className="consent-templates-header"><div><span>CONSENT OPERATIONS</span><h1>Consent Templates</h1><p>Create versioned drafts, publish only after external legal approval, and preserve every historical template.</p></div><div>{safeReturnTo && <Link to={safeReturnTo}>Return to enrollment</Link>}<button type="button" onClick={() => load()} disabled={isLoading || Boolean(mutation)}><RefreshCw size={15} className={isLoading ? 'is-spinning' : ''} /> Refresh</button></div></header>
    {error && <div className="template-alert error" role="alert">{error} <button type="button" onClick={load}>Retry</button></div>}
    {success && <div className="template-alert success" role="status"><Check size={15} /> {success}</div>}
    {isLoading ? <div className="template-loading" role="status">Loading consent-template registry…</div> : <>
      <section className="template-summary" aria-labelledby="template-readiness-title"><div><span>PUBLICATION READINESS</span><h2 id="template-readiness-title">{5 - missing.length} of 5 required templates published</h2><p>{missing.length ? `Missing: ${missing.map((item) => item.label).join(', ')}.` : 'All current Academy and Lab template types can accept new signed submissions.'}</p></div><dl><div><dt>Academy uploads</dt><dd>{academyReady ? 'Available' : 'Blocked by missing templates'}</dd></div><div><dt>Lab uploads</dt><dd>{labReady ? 'Available' : 'Blocked by missing templates'}</dd></div></dl></section>
      <section className="template-create" aria-labelledby="create-template-title"><header><div><span>NEW VERSION</span><h2 id="create-template-title">Create a draft</h2></div><p>Creation does not publish or replace the current version.</p></header><form onSubmit={createDraft} noValidate>
        {formError && <div id="template-form-error" className="template-alert error form-wide" role="alert">{formError}</div>}
        <label><span>Document type</span><select value={form.documentType} onChange={(event) => setForm((current) => ({ ...current, documentType: event.target.value }))} disabled={Boolean(mutation)} aria-describedby={formError ? 'template-form-error' : undefined} required><option value="">Select a current document</option><optgroup label="Academy">{ACADEMY_TYPES.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</optgroup><optgroup label="WOLVS Lab">{LAB_TYPES.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</optgroup></select></label>
        <label><span>Title</span><input value={form.title} onChange={(event) => setForm((current) => ({ ...current, title: event.target.value }))} disabled={Boolean(mutation)} maxLength={250} required /></label>
        <label><span>Version identifier</span><input value={form.version} onChange={(event) => setForm((current) => ({ ...current, version: event.target.value }))} disabled={Boolean(mutation)} maxLength={100} placeholder="For example, 2026.1" required /></label>
        <label><span>Effective date <small>Optional</small></span><input type="date" value={form.effectiveDate} onChange={(event) => setForm((current) => ({ ...current, effectiveDate: event.target.value }))} disabled={Boolean(mutation)} /></label>
        <label className="form-wide"><span>Template PDF</span><input ref={fileRef} type="file" accept="application/pdf,.pdf" onChange={(event) => setForm((current) => ({ ...current, document: event.target.files?.[0] || null }))} disabled={Boolean(mutation)} required /><small>PDF only, maximum 10 MB. Upload includes structural validation and mandatory malware screening before clearance.</small></label>
        <div className="template-form-actions form-wide"><button type="submit" className="primary" disabled={Boolean(mutation)}><Plus size={15} /> {mutation === 'create' ? 'Creating draft…' : 'Create draft'}</button></div>
      </form></section>
      <section className="template-group" aria-labelledby="academy-template-title"><header><span>ACADEMY</span><h2 id="academy-template-title">Academy required templates</h2><p>All three distinct documents must be published; Evaluation Terms never substitutes for Programme Policies.</p></header>{ACADEMY_TYPES.map((definition) => <TemplateHistory key={definition.value} definition={definition} templates={templates} mutation={mutation} onAction={handleAction} />)}</section>
      <section className="template-group" aria-labelledby="lab-template-title"><header><span>WOLVS LAB</span><h2 id="lab-template-title">Lab required templates</h2><p>These documents are Lab-specific and cannot satisfy Academy consent.</p></header>{LAB_TYPES.map((definition) => <TemplateHistory key={definition.value} definition={definition} templates={templates} mutation={mutation} onAction={handleAction} />)}</section>
      <section className="template-group historical" aria-labelledby="historical-template-title"><header><span>HISTORICAL ONLY</span><h2 id="historical-template-title">Deprecated template history</h2><p>Evaluation Terms remains listable and downloadable as evidence. It cannot be created, published, or used for a new consent.</p></header>{HISTORICAL_TYPES.map((definition) => <TemplateHistory key={definition.value} definition={definition} templates={templates} mutation={mutation} onAction={handleAction} />)}</section>
    </>}
    {confirmation && <ConfirmationDialog action={confirmation} currentPublished={templates.find((item) => item.document_type === confirmation.template.document_type && item.status === 'published')} busy={Boolean(mutation)} onClose={() => setConfirmation(null)} onConfirm={confirmLifecycle} />}
  </div>
}
