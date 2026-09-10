import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { getLegacyEvaluationCycles } from '../../api/evaluations'
import { dateTime, label } from './evaluationFormat'
import './Finance.css'
import './Evaluations.css'

export default function Evaluations() {
  const [params, setParams] = useSearchParams()
  const [draft, setDraft] = useState(() => Object.fromEntries(params))
  const [data, setData] = useState(null), [loading, setLoading] = useState(true), [error, setError] = useState(''), [retry, setRetry] = useState(0)
  useEffect(() => {
    const controller = new AbortController(), search = new URLSearchParams(params)
    search.set('limit', '25'); setLoading(true); setError('')
    getLegacyEvaluationCycles(search, controller.signal).then(setData).catch(e => { if (e.name !== 'AbortError') setError(e.message) }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [params, retry])
  const page = offset => { const next = new URLSearchParams(params); next.set('offset', String(offset)); setParams(next) }
  const apply = event => { event.preventDefault(); const next = new URLSearchParams(); for (const [key, value] of new FormData(event.currentTarget)) if (value) next.set(key, value); setParams(next) }
  return <div className="finance-page evaluation-page"><header className="finance-page-header"><div><p className="evaluation-eyebrow">Legacy Archive</p><h1>Historical evaluations</h1><p>Historical records only — the WOLVS student evaluation and reward programme has been retired.</p></div></header><section className="finance-registry" aria-label="Legacy evaluation archive" aria-busy={loading}>
    <form className="finance-filters" onSubmit={apply}><label>Student ID<input name="student_id" value={draft.student_id || ''} onChange={e => setDraft(d => ({ ...d, student_id: e.target.value }))} /></label><label>Enrollment ID<input name="enrollment_id" value={draft.enrollment_id || ''} onChange={e => setDraft(d => ({ ...d, enrollment_id: e.target.value }))} /></label><label>Historical status<select name="historical_status" value={draft.historical_status || ''} onChange={e => setDraft(d => ({ ...d, historical_status: e.target.value }))}><option value="">All</option><option value="not_started">Not started</option><option value="in_progress">In progress</option><option value="passed">Passed</option><option value="failed">Failed</option></select></label><div className="finance-filter-actions"><button type="submit">Apply filters</button><button type="button" onClick={() => { setDraft({}); setParams({}) }}>Reset</button></div></form>
    {loading ? <div className="finance-state" role="status">Loading historical records…</div> : error ? <div className="finance-state" role="alert"><h2>Unable to load archive</h2><p>{error}</p><button onClick={() => setRetry(n => n + 1)}>Try again</button></div> : !data?.items.length ? <div className="finance-state"><h2>No historical evaluations</h2><p>The archive is empty.</p></div> : <><div className="finance-table-wrap"><table className="finance-table"><thead><tr><th>Student</th><th>Enrollment</th><th>Cycle</th><th>Historical status</th><th>Created</th><th>Details</th></tr></thead><tbody>{data.items.map(row => <tr key={row.id}><td>{row.student_name}</td><td>{row.enrollment_id}</td><td>{row.cycle_number}</td><td><span className={`finance-status ${row.historical_status}`}>{label(row.historical_status)}</span></td><td>{dateTime(row.created_at)}</td><td><Link to={`/admin/enrollments/${row.enrollment_id}/evaluation`}>View archive</Link></td></tr>)}</tbody></table></div><nav className="finance-pagination" aria-label="Archive pages"><span>{data.total} records</span><div><button disabled={data.offset === 0} onClick={() => page(Math.max(0, data.offset - 25))}>Previous</button><button disabled={data.offset + 25 >= data.total} onClick={() => page(data.offset + 25)}>Next</button></div></nav></>}
  </section></div>
}
