import { useEffect, useState } from 'react'
import { Link, NavLink, useSearchParams } from 'react-router-dom'
import { getLegacyEvaluationCycles, getLegacyRewards } from '../../api/evaluations'
import { dateTime, label, money } from './evaluationFormat'
import './Finance.css'
import './Evaluations.css'
import './Archives.css'

function ArchiveTabs({ view }) {
  return <nav className="archive-tabs" aria-label="Archived record views">
    <NavLink to="/admin/archives?view=evaluations" className={view === 'evaluations' ? 'active' : ''} aria-current={view === 'evaluations' ? 'page' : undefined}>Historical Evaluations</NavLink>
    <NavLink to="/admin/archives?view=rewards" className={view === 'rewards' ? 'active' : ''} aria-current={view === 'rewards' ? 'page' : undefined}>Historical Rewards</NavLink>
  </nav>
}

function EvaluationArchive({ params, setParams }) {
  const [draft, setDraft] = useState(() => Object.fromEntries(params))
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const query = params.toString()

  useEffect(() => {
    const controller = new AbortController()
    const requestParams = Object.fromEntries(new URLSearchParams(query))
    requestParams.limit = 25
    setLoading(true)
    setError('')
    getLegacyEvaluationCycles(requestParams, controller.signal).then(setData).catch((requestError) => {
      if (requestError.name !== 'AbortError') setError(requestError.message || 'Unable to load historical evaluations.')
    }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [query])

  function apply(event) {
    event.preventDefault()
    const next = new URLSearchParams({ view: 'evaluations' })
    for (const [key, value] of new FormData(event.currentTarget)) if (value) next.set(key, value)
    setParams(next)
  }

  function page(offset) {
    const next = new URLSearchParams(params)
    next.set('offset', String(offset))
    setParams(next)
  }

  return <>
    <form className="finance-filters archive-filters" onSubmit={apply} aria-label="Historical evaluation filters">
      <label>Student ID<input name="student_id" value={draft.student_id || ''} onChange={(event) => setDraft((current) => ({ ...current, student_id: event.target.value }))} /></label>
      <label>Enrollment ID<input name="enrollment_id" value={draft.enrollment_id || ''} onChange={(event) => setDraft((current) => ({ ...current, enrollment_id: event.target.value }))} /></label>
      <label>Historical status<select name="historical_status" value={draft.historical_status || ''} onChange={(event) => setDraft((current) => ({ ...current, historical_status: event.target.value }))}><option value="">All</option><option value="not_started">Not started</option><option value="in_progress">In progress</option><option value="passed">Passed</option><option value="failed">Failed</option></select></label>
      <div className="finance-filter-actions"><button type="submit">Apply filters</button><button type="button" onClick={() => { setDraft({}); setParams({ view: 'evaluations' }) }}>Reset</button></div>
    </form>
    {loading ? <div className="finance-state" role="status">Loading historical records...</div> : error ? <div className="finance-state" role="alert"><h2>Unable to load archive</h2><p>{error}</p></div> : !data?.items.length ? <div className="finance-state"><h2>No historical evaluations</h2><p>The archive is empty.</p></div> : <><div className="finance-table-wrap" tabIndex="0" role="region" aria-label="Historical evaluations table"><table className="finance-table"><thead><tr><th scope="col">Student</th><th scope="col">Enrollment</th><th scope="col">Cycle</th><th scope="col">Historical status</th><th scope="col">Created</th><th scope="col">Details</th></tr></thead><tbody>{data.items.map((row) => <tr key={row.id}><td>{row.student_name}</td><td>{row.enrollment_id}</td><td>{row.cycle_number}</td><td><span className={`finance-status ${row.historical_status}`}>{label(row.historical_status)}</span></td><td>{dateTime(row.created_at)}</td><td><Link to={`/admin/enrollments/${row.enrollment_id}/evaluation`}>View archive</Link></td></tr>)}</tbody></table></div><nav className="finance-pagination" aria-label="Historical evaluation pages"><span>{data.total} records</span><div><button type="button" disabled={data.offset === 0} onClick={() => page(Math.max(0, data.offset - 25))}>Previous</button><button type="button" disabled={data.offset + 25 >= data.total} onClick={() => page(data.offset + 25)}>Next</button></div></nav></>}
  </>
}

function RewardsArchive({ params }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const query = params.toString()

  useEffect(() => {
    const controller = new AbortController()
    getLegacyRewards({ ...Object.fromEntries(new URLSearchParams(query)), limit: 100 }, controller.signal).then(setData).catch((requestError) => {
      if (requestError.name !== 'AbortError') setError(requestError.message || 'Unable to load historical rewards.')
    })
    return () => controller.abort()
  }, [query])

  if (error) return <div className="finance-state" role="alert"><h2>Unable to load archive</h2><p>{error}</p></div>
  if (!data) return <div className="finance-state" role="status">Loading historical rewards...</div>
  if (!data.items.length) return <div className="finance-state"><h2>No historical rewards</h2><p>The archive is empty.</p></div>
  return <><div className="finance-table-wrap" tabIndex="0" role="region" aria-label="Historical rewards table"><table className="finance-table"><thead><tr><th scope="col">Student</th><th scope="col">Cycle</th><th scope="col">Student amount</th><th scope="col">Retained amount</th><th scope="col">Historical status</th><th scope="col">Received</th><th scope="col">Disbursed</th></tr></thead><tbody>{data.items.map((row) => <tr key={row.id}><td>{row.student_name}</td><td>{row.cycle_number}</td><td>{money(row.amount_to_student)}</td><td>{money(row.amount_retained_by_wolvstreet)}</td><td>{label(row.historical_status)}</td><td>{dateTime(row.received_at)}</td><td>{dateTime(row.paid_to_student_at)}</td></tr>)}</tbody></table></div><p className="archive-record-count">{data.items.length} historical reward records · read-only</p></>
}

export default function Archives() {
  const [params, setParams] = useSearchParams()
  const view = params.get('view') === 'rewards' ? 'rewards' : 'evaluations'
  return <div className="finance-page archive-page">
    <header className="finance-page-header"><div><span className="page-kicker">ARCHIVED RECORDS</span><h2>Archived Records</h2><p>Retired evaluation and reward history is preserved for audit and reconciliation. This area is read-only; the business no longer offers evaluations or rewards.</p></div></header>
    <ArchiveTabs view={view} />
    <section className="archive-notice" aria-label="Archived records notice"><strong>Retired and read-only</strong><span>These historical records do not contribute to current Academy or WOLVS Lab operations.</span></section>
    <section className="finance-registry archive-registry" aria-label={view === 'rewards' ? 'Historical rewards archive' : 'Historical evaluations archive'} aria-busy={view === 'evaluations' ? undefined : undefined}>
      {view === 'rewards' ? <RewardsArchive params={params} /> : <EvaluationArchive params={params} setParams={setParams} />}
    </section>
  </div>
}
