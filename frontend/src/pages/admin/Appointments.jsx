import Modal from '../../components/Modal'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { CalendarClock, ChevronLeft, ChevronRight, MapPin, Plus, RotateCw, Search, X } from 'lucide-react'
import { getLeads } from '../../api/leads'
import { listAppointments, rescheduleAppointment, scheduleAppointment, updateAppointmentStatus } from '../../api/appointments'
import './Appointments.css'

const STATUS = { scheduled: 'Scheduled', completed: 'Completed', cancelled: 'Cancelled', no_show: 'No-show', rescheduled: 'Rescheduled' }
const MODE = { offline: 'Offline', phone: 'Phone', video: 'Video' }
const TERMINAL = new Set(['completed', 'cancelled', 'no_show', 'rescheduled'])
const PAGE_SIZE = 25

function normalizeOffsetInstant(value) {
  const candidate = value.trim()
  if (!/(?:Z|[+-]\d{2}:\d{2})$/.test(candidate)) return ''
  return Number.isNaN(new Date(candidate).getTime()) ? '' : candidate
}

function formatInstant(value, timezone = 'Asia/Kolkata') {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'Date unavailable'
  try {
    return new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeStyle: 'short', timeZone: timezone }).format(date)
  } catch { return new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC' }).format(date) }
}

function AppointmentForm({ appointment, leads, onClose, onSaved }) {
  const isReschedule = Boolean(appointment)
  const [form, setForm] = useState({ lead_id: appointment?.lead_id || '', scheduled_at: '', timezone: appointment?.timezone || 'Asia/Kolkata', duration_minutes: appointment?.duration_minutes || 30, mode: appointment?.mode || 'offline', location: appointment?.location || '', internal_notes: appointment?.internal_notes || '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const update = event => setForm(current => ({ ...current, [event.target.name]: event.target.value }))
  async function submit(event) {
    event.preventDefault(); if (busy) return
    const scheduledAt = normalizeOffsetInstant(form.scheduled_at)
    if (!scheduledAt || (!isReschedule && !form.lead_id)) { setError('Choose a lead and enter a future appointment time with an explicit UTC offset.'); return }
    setBusy(true); setError('')
    const payload = { scheduled_at: scheduledAt, timezone: form.timezone.trim(), duration_minutes: Number(form.duration_minutes), mode: form.mode, location: form.location.trim() || null, internal_notes: form.internal_notes.trim() || null }
    try { onSaved(isReschedule ? await rescheduleAppointment(appointment.id, payload) : await scheduleAppointment(form.lead_id, payload)) }
    catch (requestError) { setError(requestError.message || `Unable to ${isReschedule ? 'reschedule' : 'schedule'} this appointment.`) }
    finally { setBusy(false) }
  }
  return <Modal onClose={onClose} busy={busy} aria-labelledby="appointment-form-title"><div className="admin-dialog-backdrop"><section className="admin-dialog appointment-dialog">
    <header><div><span className="admin-page-kicker">ADMISSIONS</span><h2 id="appointment-form-title">{isReschedule ? 'Reschedule appointment' : 'Schedule appointment'}</h2><p>{isReschedule ? 'The original record remains in history.' : 'Times are stored as UTC and displayed in the selected timezone.'}</p></div><button className="admin-icon-button" type="button" onClick={onClose} disabled={busy} aria-label="Close appointment form"><X size={18} /></button></header>
    <form className="admin-form" onSubmit={submit}>{error && <div className="admin-alert admin-alert--error" role="alert">{error}</div>}
      {!isReschedule && <label className="admin-field admin-form-wide"><span>Lead <b aria-hidden="true">*</b></span><select name="lead_id" value={form.lead_id} onChange={update} disabled={busy} required><option value="">Select a lead</option>{leads.map(lead => <option key={lead.id} value={lead.id}>{lead.full_name} · {lead.email}</option>)}</select></label>}
      <label className="admin-field"><span>Date/time with UTC offset <b aria-hidden="true">*</b></span><input type="text" name="scheduled_at" value={form.scheduled_at} onChange={update} disabled={busy} placeholder="2026-09-20T10:30:00+05:30" required /><small className="admin-help-text">Use ISO 8601 with Z or an explicit offset. The backend stores the instant in UTC.</small></label>
      <label className="admin-field"><span>Display timezone</span><input name="timezone" value={form.timezone} onChange={update} disabled={busy} required /><small className="admin-help-text">IANA timezone, for example Asia/Kolkata.</small></label>
      <label className="admin-field"><span>Mode</span><select name="mode" value={form.mode} onChange={update} disabled={busy}>{Object.entries(MODE).map(([value,label]) => <option key={value} value={value}>{label}</option>)}</select></label>
      <label className="admin-field"><span>Duration</span><select name="duration_minutes" value={form.duration_minutes} onChange={update} disabled={busy}>{[15,30,45,60,90,120].map(value => <option key={value} value={value}>{value} minutes</option>)}</select></label>
      <label className="admin-field admin-form-wide"><span>Location or joining instructions</span><textarea name="location" value={form.location} onChange={update} disabled={busy} rows="2" /></label>
      <label className="admin-field admin-form-wide"><span>Internal notes</span><textarea name="internal_notes" value={form.internal_notes} onChange={update} disabled={busy} rows="3" /></label>
      <div className="admin-form-actions admin-form-wide"><button className="admin-button admin-button--secondary" type="button" onClick={onClose} disabled={busy}>Cancel</button><button className="admin-button" type="submit" disabled={busy}>{busy ? 'Saving…' : isReschedule ? 'Reschedule' : 'Schedule appointment'}</button></div>
    </form>
  </section></div></Modal>
}

export default function Appointments() {
  const [page, setPage] = useState({ items: [], total: 0, limit: PAGE_SIZE, offset: 0 })
  const [leads, setLeads] = useState([])
  const [filters, setFilters] = useState({ status: '', mode: '', upcoming: 'true', search: '' })
  const [offset, setOffset] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [busyId, setBusyId] = useState('')
  const [formTarget, setFormTarget] = useState(undefined)
  const load = useCallback(async () => { setLoading(true); setError(''); try { const result = await listAppointments({ status: filters.status, mode: filters.mode, upcoming: filters.upcoming === '' ? null : filters.upcoming, limit: PAGE_SIZE, offset }); setPage(result); try { setLeads(await getLeads()) } catch { setLeads([]) } } catch (requestError) { setError(requestError.message || 'Unable to load appointments.') } finally { setLoading(false) } }, [filters.status, filters.mode, filters.upcoming, offset])
  useEffect(() => { load() }, [load])
  const visible = useMemo(() => { const q=filters.search.trim().toLowerCase(); return q ? page.items.filter(item => [item.lead_name,item.lead_email,item.lead_phone,item.location].filter(Boolean).some(value => value.toLowerCase().includes(q))) : page.items }, [page.items, filters.search])
  const updateFilter = event => { setFilters(current => ({ ...current, [event.target.name]: event.target.value })); if (event.target.name !== 'search') setOffset(0) }
  async function transition(item, status) { if (busyId) return; if (status === 'cancelled' && !window.confirm('Cancel this appointment? This terminal status cannot be reopened.')) return; setBusyId(item.id); setError(''); try { await updateAppointmentStatus(item.id,status); await load() } catch (requestError) { setError(requestError.message || 'Unable to update appointment status.') } finally { setBusyId('') } }
  const reset = () => { setFilters({ status:'',mode:'',upcoming:'true',search:'' }); setOffset(0) }
  return <div className="admin-page appointments-page"><header className="admin-page-header"><div className="admin-page-title-block"><span className="admin-page-kicker">ADMISSIONS</span><h2 className="admin-page-title">Appointments</h2><p className="admin-page-description">Schedule and manage admission conversations. Displayed in each record’s configured timezone.</p></div><button className="admin-button" type="button" onClick={() => setFormTarget(null)}><Plus size={16}/>Schedule appointment</button></header>
    {error && <div className="admin-alert admin-alert--error" role="alert"><span>{error}</span><button className="admin-button admin-button--secondary" type="button" onClick={load}><RotateCw size={15}/>Retry</button></div>}
    <section className="admin-data-surface" aria-busy={loading} aria-labelledby="appointments-list-title"><div className="admin-section-header"><div><h3 id="appointments-list-title">Admission schedule</h3><p>{loading ? 'Loading appointments…' : `${page.total} appointment${page.total === 1 ? '' : 's'}`}</p></div></div>
      <div className="admin-filter-toolbar"><label className="admin-field admin-filter-search"><span>Search this page</span><div className="admin-input-with-icon"><Search size={16}/><input name="search" value={filters.search} onChange={updateFilter} placeholder="Lead, contact or location"/></div></label><label className="admin-field"><span>Time</span><select name="upcoming" value={filters.upcoming} onChange={updateFilter}><option value="true">Upcoming</option><option value="false">Past</option><option value="">All dates</option></select></label><label className="admin-field"><span>Status</span><select name="status" value={filters.status} onChange={updateFilter}><option value="">All statuses</option>{Object.entries(STATUS).map(([v,l])=><option key={v} value={v}>{l}</option>)}</select></label><label className="admin-field"><span>Mode</span><select name="mode" value={filters.mode} onChange={updateFilter}><option value="">All modes</option>{Object.entries(MODE).map(([v,l])=><option key={v} value={v}>{l}</option>)}</select></label><button className="admin-button admin-button--quiet" type="button" onClick={reset}>Reset filters</button></div>
      {loading ? <div className="admin-table-loading" role="status">Loading appointment schedule…</div> : !visible.length ? <div className="admin-empty-state"><CalendarClock size={28}/><h3>{page.total ? 'No appointments match these filters' : 'No appointments scheduled'}</h3><p>{page.total ? 'Reset filters to see the complete schedule.' : 'Schedule an admission appointment for an existing lead.'}</p>{page.total ? <button className="admin-button admin-button--secondary" onClick={reset}>Reset filters</button> : <button className="admin-button" onClick={() => setFormTarget(null)}>Schedule appointment</button>}</div> : <div className="admin-table-scroll" tabIndex="0" role="region" aria-label="Admission appointments table"><table className="admin-record-table"><caption className="visually-hidden">Admission appointments</caption><thead><tr><th>Lead</th><th>Date and timezone</th><th>Mode</th><th>Status</th><th>Instructions</th><th>Actions</th></tr></thead><tbody>{visible.map(item => <tr key={item.id}><td><strong>{item.lead_name}</strong><span>{item.lead_email}</span><span>{item.lead_phone}</span></td><td><strong>{formatInstant(item.scheduled_at,item.timezone)}</strong><span>{item.timezone} · {item.duration_minutes} min</span></td><td><span className="admin-status-badge admin-status-badge--info">{MODE[item.mode] || `Unknown (${item.mode})`}</span></td><td><span className={`admin-status-badge admin-status-badge--${item.status === 'completed' ? 'success' : item.status === 'scheduled' ? 'pending' : item.status === 'cancelled' ? 'error' : 'historical'}`}>{STATUS[item.status] || `Unknown (${item.status})`}</span></td><td><span className="appointment-instructions" title={item.location || 'Not provided'}><MapPin size={14}/>{item.location || 'Not provided'}</span></td><td><div className="admin-row-actions">{!TERMINAL.has(item.status) && <><button className="admin-button admin-button--quiet" disabled={Boolean(busyId)} onClick={()=>setFormTarget(item)}>Reschedule</button><button className="admin-button admin-button--quiet" disabled={Boolean(busyId)} onClick={()=>transition(item,'completed')}>Complete</button><button className="admin-button admin-button--quiet" disabled={Boolean(busyId)} onClick={()=>transition(item,'no_show')}>No-show</button><button className="admin-button admin-button--destructive" disabled={Boolean(busyId)} onClick={()=>transition(item,'cancelled')}>Cancel</button></>}</div></td></tr>)}</tbody></table></div>}
      {!loading && page.total > 0 && <footer className="admin-pagination"><span>Showing {offset + 1}–{Math.min(offset + page.items.length,page.total)} of {page.total}</span><div><button className="admin-button admin-button--secondary" disabled={!offset} onClick={()=>setOffset(value=>Math.max(0,value-PAGE_SIZE))}><ChevronLeft size={15}/>Previous</button><button className="admin-button admin-button--secondary" disabled={offset + PAGE_SIZE >= page.total} onClick={()=>setOffset(value=>value+PAGE_SIZE)}>Next<ChevronRight size={15}/></button></div></footer>}
    </section>{formTarget !== undefined && <AppointmentForm appointment={formTarget} leads={leads.filter(lead => !['converted','closed'].includes(lead.status))} onClose={()=>setFormTarget(undefined)} onSaved={()=>{setFormTarget(undefined);load()}}/>}
  </div>
}
