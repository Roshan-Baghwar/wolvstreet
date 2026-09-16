import Modal from '../../components/Modal'
import { useEffect, useMemo, useRef, useState } from 'react'
import { CheckCircle2, ChevronRight, Eye, Search, Users, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import { convertLeadToStudent, getLeads, updateLeadStatus } from '../../api/leads'
import './Leads.css'

const LEAD_STATUS = {
  new: { label: 'New', tone: 'active' },
  assigned: { label: 'Assigned', tone: 'active' },
  contacted: { label: 'Contacted', tone: 'active' },
  follow_up: { label: 'Follow-up', tone: 'active' },
  interested: { label: 'Interested', tone: 'active' },
  visit_scheduled: { label: 'Visit Scheduled', tone: 'active' },
  converted: { label: 'Converted', tone: 'success' },
  not_interested: { label: 'Not Interested', tone: 'muted' },
  unreachable: { label: 'Unreachable', tone: 'warning' },
  closed: { label: 'Closed', tone: 'muted' },
}

const STATUS_FILTER_OPTIONS = Object.entries(LEAD_STATUS)

// Assigned is displayable/filterable, but becomes a destination only after a
// future CRM sprint adds a real staff assignee relationship.
const STATUS_UPDATE_OPTIONS = STATUS_FILTER_OPTIONS.filter(([value]) => !['assigned', 'converted'].includes(value))

const SUMMARY_STATUSES = [
  { status: 'new', label: 'New' },
  { status: 'follow_up', label: 'Follow-up' },
  { status: 'interested', label: 'Interested' },
  { status: 'visit_scheduled', label: 'Visits Scheduled' },
]

function getInitials(name) {
  return name.trim().split(/\s+/).filter(Boolean).slice(0, 2)
    .map((word) => word.charAt(0)).join('').toUpperCase() || 'L'
}

function formatDate(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '--'

  return new Intl.DateTimeFormat('en-GB', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  }).format(date)
}

function formatInterest(value) {
  if (value === 'academy') return 'Academy'
  if (value === 'lab') return 'WOLVS Lab'
  if (value === 'wolvs_floor') return 'WOLVS Floor'
  return value ? `Unknown (${value})` : 'Not specified'
}

function StatusBadge({ status }) {
  const config = LEAD_STATUS[status] || { label: status, tone: 'muted' }
  const sharedTone = config.tone === 'success' ? 'success' : config.tone === 'warning' ? 'warning' : config.tone === 'muted' ? 'historical' : 'info'
  return <span className={`lead-status lead-status-${config.tone} admin-status-badge admin-status-badge--${sharedTone}`}>{config.label}</span>
}

function LeadDrawer({ lead, onClose, onUpdated }) {
  const [nextStatus, setNextStatus] = useState(
    ['assigned', 'converted'].includes(lead.status) ? '' : lead.status,
  )
  const [isUpdating, setIsUpdating] = useState(false)
  const [statusError, setStatusError] = useState('')
  const [statusSuccess, setStatusSuccess] = useState('')
  const [isConfirmingConversion, setIsConfirmingConversion] = useState(false)
  const [isConverting, setIsConverting] = useState(false)
  const [conversionError, setConversionError] = useState('')
  const [conversionSuccess, setConversionSuccess] = useState('')
  const closeButtonRef = useRef(null)
  const isBusy = isUpdating || isConverting

  useEffect(() => {
    closeButtonRef.current?.focus()
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'

    return () => {
      document.body.style.overflow = previousOverflow
    }
  }, [])

  useEffect(() => {
    function handleKeyDown(event) {
      if (event.key === 'Escape' && !isBusy) onClose()
    }

    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [isBusy, onClose])

  useEffect(() => {
    setNextStatus(['assigned', 'converted'].includes(lead.status) ? '' : lead.status)
  }, [lead.id, lead.status])

  async function handleUpdate(event) {
    event.preventDefault()
    if (isBusy || !nextStatus || nextStatus === lead.status) return

    setStatusError('')
    setStatusSuccess('')
    setIsUpdating(true)

    try {
      const updatedLead = await updateLeadStatus(lead.id, nextStatus)
      onUpdated(updatedLead)
      setStatusSuccess(`Status updated to ${LEAD_STATUS[updatedLead.status].label}.`)
    } catch (requestError) {
      setStatusError(requestError.message || 'Unable to update lead status.')
    } finally {
      setIsUpdating(false)
    }
  }

  async function handleConvert() {
    if (isBusy || lead.status === 'converted') return

    setConversionError('')
    setConversionSuccess('')
    setStatusError('')
    setStatusSuccess('')
    setIsConverting(true)

    try {
      const student = await convertLeadToStudent(lead.id)
      onUpdated({ ...lead, status: 'converted' })
      setIsConfirmingConversion(false)
      setConversionSuccess(`Student created successfully for ${student.full_name || lead.full_name}.`)
    } catch (requestError) {
      setConversionError(requestError.message || 'Unable to convert lead to student.')
    } finally {
      setIsConverting(false)
    }
  }

  function handleBackdrop(event) {
    if (event.target === event.currentTarget && !isBusy) onClose()
  }

  return (
    <Modal onClose={onClose} busy={isBusy} aria-labelledby="lead-drawer-title"><div className="lead-drawer-backdrop" onMouseDown={handleBackdrop}>
      <aside
        className="lead-drawer"
        aria-labelledby="lead-drawer-title"
      >
        <header className="lead-drawer-header">
          <div>
            <span>LEAD DETAILS</span>
            <h2 id="lead-drawer-title">{lead.full_name}</h2>
          </div>
          <button
            ref={closeButtonRef}
            type="button"
            aria-label="Close lead details"
            onClick={onClose}
            disabled={isBusy}
          >
            <X size={19} strokeWidth={1.8} />
          </button>
        </header>

        <div className="lead-drawer-content">
          <div className="lead-drawer-status">
            <span>Current Status</span>
            <StatusBadge status={lead.status} />
          </div>

          <dl className="lead-detail-list">
            <div><dt>Phone</dt><dd><a href={`tel:${lead.phone}`}>{lead.phone}</a></dd></div>
            <div><dt>Email</dt><dd><a href={`mailto:${lead.email}`}>{lead.email}</a></dd></div>
            <div><dt>Interested In</dt><dd>{formatInterest(lead.interested_in)}</dd></div>
            <div><dt>Received</dt><dd>{formatDate(lead.created_at)}</dd></div>
          </dl>

          <section className="lead-message">
            <h3>Original Message</h3>
            <p>{lead.message?.trim() || 'No message provided.'}</p>
          </section>

          <section className="lead-conversion-section" aria-labelledby="lead-conversion-title">
            <div className="lead-conversion-heading">
              <div>
                <h3 id="lead-conversion-title">Convert to Student</h3>
                <p>Create a Student record using this lead's existing name, email, and phone.</p>
              </div>
            </div>

            {conversionError && (
              <div className="lead-drawer-alert lead-drawer-error" role="alert">{conversionError}</div>
            )}
            {conversionSuccess && (
              <div className="lead-drawer-alert lead-drawer-success" role="status">{conversionSuccess}</div>
            )}

            {lead.status === 'converted' ? (
              <div className="lead-converted-state">
                <CheckCircle2 size={18} aria-hidden="true" />
                <span>Converted to Student</span>
              </div>
            ) : isConfirmingConversion ? (
              <div className="lead-conversion-confirmation">
                <strong>Convert this lead?</strong>
                <p>A Student record will be created and the lead will become converted. This does not enroll the student in an Academy program.</p>
                <div className="lead-conversion-actions">
                  <button type="button" onClick={() => setIsConfirmingConversion(false)} disabled={isConverting}>
                    Cancel
                  </button>
                  <button type="button" onClick={handleConvert} disabled={isConverting}>
                    {isConverting ? 'Converting...' : 'Convert Lead'}
                  </button>
                </div>
              </div>
            ) : (
              <button
                type="button"
                className="lead-convert-button"
                onClick={() => {
                  setConversionError('')
                  setIsConfirmingConversion(true)
                }}
                disabled={isBusy}
              >
                Convert to Student
              </button>
            )}
          </section>

          {lead.status !== 'converted' && <form className="lead-status-form" onSubmit={handleUpdate}>
            <h3>Update Status</h3>

            {statusError && <div className="lead-drawer-alert lead-drawer-error" role="alert">{statusError}</div>}
            {statusSuccess && <div className="lead-drawer-alert lead-drawer-success" role="status">{statusSuccess}</div>}

            <label>
              <span>New status</span>
              <select value={nextStatus} onChange={(event) => setNextStatus(event.target.value)} disabled={isBusy}>
                {lead.status === 'assigned' && <option value="">Select a status</option>}
                {STATUS_UPDATE_OPTIONS.map(([value, config]) => (
                  <option value={value} key={value}>{config.label}</option>
                ))}
              </select>
            </label>

            <button
              type="submit"
              disabled={isBusy || !nextStatus || nextStatus === lead.status}
            >
              {isUpdating ? 'Updating...' : 'Update Status'}
            </button>
          </form>}
        </div>
      </aside>
    </div></Modal>
  )
}

function LeadsPage() {
  const [leads, setLeads] = useState([])
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [interestFilter, setInterestFilter] = useState('all')
  const [selectedLeadId, setSelectedLeadId] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let isCurrent = true

    async function loadLeads() {
      try {
        const data = await getLeads()
        if (isCurrent) setLeads(data)
      } catch (requestError) {
        if (isCurrent) setError(requestError.message || 'Unable to load leads.')
      } finally {
        if (isCurrent) setIsLoading(false)
      }
    }

    loadLeads()
    return () => {
      isCurrent = false
    }
  }, [])

  const summaryCounts = useMemo(() => Object.fromEntries(
    SUMMARY_STATUSES.map(({ status }) => [
      status,
      leads.filter((lead) => lead.status === status).length,
    ]),
  ), [leads])

  const filteredLeads = useMemo(() => {
    const query = search.trim().toLowerCase()

    return leads.filter((lead) => {
      const matchesStatus = statusFilter === 'all' || lead.status === statusFilter
      const matchesInterest = interestFilter === 'all' || (interestFilter === 'unspecified' ? !lead.interested_in : lead.interested_in === interestFilter)
      const matchesSearch = !query || [lead.full_name, lead.email, lead.phone, lead.message || '']
        .some((value) => value.toLowerCase().includes(query))
      return matchesStatus && matchesInterest && matchesSearch
    })
  }, [leads, search, statusFilter, interestFilter])

  const selectedLead = leads.find((lead) => lead.id === selectedLeadId) || null
  const countLabel = `${filteredLeads.length} ${filteredLeads.length === 1 ? 'lead' : 'leads'}`
  const isDatabaseEmpty = !isLoading && !error && leads.length === 0
  const hasNoMatches = !isLoading && !error && leads.length > 0 && filteredLeads.length === 0

  function handleLeadUpdated(updatedLead) {
    setLeads((current) => current.map((lead) => (
      lead.id === updatedLead.id ? updatedLead : lead
    )))
  }

  return (
    <div className="leads-page admin-page core-page">
      <header className="leads-page-header admin-page-header">
        <div><span className="page-kicker admin-page-kicker">ACADEMY CRM</span>
        <h2 className="admin-page-title">Leads</h2>
        <p className="admin-page-description">Manage enquiries and move prospects through the admissions pipeline.</p></div>
        <Link className="admin-button admin-button--secondary" to="/admin/appointments">View appointments</Link>
      </header>

      <section className="lead-summary-grid" aria-label="Lead pipeline summary">
        {SUMMARY_STATUSES.map(({ status, label }) => (
          <article className="lead-summary-card" key={status}>
            <span>{label}</span>
            <strong>{isLoading ? '--' : summaryCounts[status]}</strong>
          </article>
        ))}
      </section>

      {error && <div className="leads-page-alert admin-alert admin-alert--error" role="alert">{error}</div>}

      <section className="leads-panel admin-data-surface" aria-busy={isLoading} aria-label="Admissions leads">
        <div className="leads-toolbar admin-filter-toolbar">
          <label className="leads-search">
            <Search size={16} strokeWidth={1.8} aria-hidden="true" />
            <span className="visually-hidden">Search leads</span>
            <input
              type="search"
              placeholder="Search leads..."
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              disabled={isLoading || isDatabaseEmpty}
            />
          </label>

          <label className="leads-filter">
            <span className="visually-hidden">Filter by status</span>
            <select
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
              disabled={isLoading || isDatabaseEmpty}
            >
              <option value="all">All statuses</option>
              {STATUS_FILTER_OPTIONS.map(([value, config]) => (
                <option value={value} key={value}>{config.label}</option>
              ))}
            </select>
          </label>

          <label className="leads-filter">
            <span className="visually-hidden">Filter by interest</span>
            <select value={interestFilter} onChange={(event) => setInterestFilter(event.target.value)} disabled={isLoading || isDatabaseEmpty}>
              <option value="all">All interests</option>
              <option value="academy">Academy</option>
              <option value="lab">WOLVS Lab</option>
              <option value="wolvs_floor">WOLVS Floor</option>
              <option value="unspecified">Not specified</option>
            </select>
          </label>

          <span className="leads-count">{isLoading ? 'Loading leads...' : countLabel}</span>
          <button type="button" className="admin-button admin-button--quiet" disabled={search === '' && statusFilter === 'all' && interestFilter === 'all'} onClick={() => { setSearch(''); setStatusFilter('all'); setInterestFilter('all') }}>Reset filters</button>
        </div>

        {isLoading ? (
          <div className="leads-loading" role="status" aria-label="Loading leads">
            {[1, 2, 3, 4].map((row) => <span key={row} />)}
          </div>
        ) : isDatabaseEmpty ? (
          <div className="leads-empty-state">
            <span className="leads-empty-icon"><Users size={24} strokeWidth={1.6} /></span>
            <h3>No leads yet</h3>
            <p>New enquiries from the WOLVS website will appear here.</p>
          </div>
        ) : hasNoMatches ? (
          <div className="leads-empty-state">
            <span className="leads-empty-icon"><Search size={24} strokeWidth={1.6} /></span>
            <h3>No matching leads</h3>
            <p>Try adjusting your search or status filter.</p>
          </div>
        ) : error ? (
          <div className="leads-empty-state">
            <span className="leads-empty-icon"><Users size={24} strokeWidth={1.6} /></span>
            <h3>Lead records unavailable</h3>
            <p>The workspace will remain available while the request issue is resolved.</p>
          </div>
        ) : (
          <>
            <div className="leads-table-wrap admin-table-scroll" tabIndex="0" role="region" aria-label="Leads table">
              <table className="leads-table admin-record-table"><caption className="visually-hidden">Admissions leads</caption>
                <thead>
                  <tr>
                    <th>Lead</th>
                    <th>Contact</th>
                    <th>Interested In</th>
                    <th>Message</th>
                    <th>Status</th>
                    <th>Received</th>
                    <th><span className="visually-hidden">Actions</span></th>
                  </tr>
                </thead>
                <tbody>
                  {filteredLeads.map((lead) => (
                    <tr key={lead.id}>
                      <td>
                        <div className="lead-identity">
                          <span className="lead-avatar">{getInitials(lead.full_name)}</span>
                          <strong>{lead.full_name}</strong>
                        </div>
                      </td>
                      <td>
                        <div className="lead-contact">
                          <a href={`mailto:${lead.email}`} onClick={(event) => event.stopPropagation()}>{lead.email}</a>
                          <a href={`tel:${lead.phone}`} onClick={(event) => event.stopPropagation()}>{lead.phone}</a>
                        </div>
                      </td>
                      <td>{formatInterest(lead.interested_in)}</td>
                      <td><span className="lead-message-preview" title={lead.message || 'No message provided'}>{lead.message?.trim() || 'No message provided'}</span></td>
                      <td><StatusBadge status={lead.status} /></td>
                      <td>{formatDate(lead.created_at)}</td>
                      <td>
                        <button
                          type="button"
                          className="lead-view-button"
                          onClick={(event) => {
                            event.stopPropagation()
                            setSelectedLeadId(lead.id)
                          }}
                        >
                          <Eye size={15} aria-hidden="true" /> View
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="leads-mobile-list">
              {filteredLeads.map((lead) => (
                <article className="lead-mobile-card" key={lead.id}>
                  <div className="lead-mobile-heading">
                    <span className="lead-avatar">{getInitials(lead.full_name)}</span>
                    <strong>{lead.full_name}</strong>
                    <StatusBadge status={lead.status} />
                  </div>
                  <span className="lead-mobile-interest">{formatInterest(lead.interested_in)}</span>
                  <span className="lead-message-preview" title={lead.message || 'No message provided'}>{lead.message?.trim() || 'No message provided'}</span>
                  <a href={`mailto:${lead.email}`}>{lead.email}</a>
                  <a href={`tel:${lead.phone}`}>{lead.phone}</a>
                  <span>{formatDate(lead.created_at)}</span>
                  <button type="button" onClick={() => setSelectedLeadId(lead.id)}>
                    View Lead <ChevronRight size={16} aria-hidden="true" />
                  </button>
                </article>
              ))}
            </div>
          </>
        )}
      </section>

      {selectedLead && (
        <LeadDrawer
          lead={selectedLead}
          onClose={() => setSelectedLeadId(null)}
          onUpdated={handleLeadUpdated}
        />
      )}
    </div>
  )
}

export default LeadsPage
