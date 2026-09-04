import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { getEvaluations } from '../../api/evaluations'
import { listProducts } from '../../api/products'
import { label, dateOnly } from './evaluationFormat'
import './Finance.css'
import './Evaluations.css'

function Progress({ row }) {
  return <><strong>{label(row.latest_result)}</strong><span>{row.active_stage ? label(row.active_stage) : `${row.used_opportunity_count} of ${row.opportunity_count} opportunities used`}</span></>
}
function Opportunity({ row }) {
  return row.completed ? 'Unavailable: Academy completed' : row.available_opportunity ? `Opportunity ${row.available_opportunity} available` : row.next_opportunity ? `Opportunity ${row.next_opportunity} opens ${dateOnly(row.next_available_from)}` : 'No opportunity currently available'
}

export default function Evaluations() {
  const [params, setParams] = useSearchParams()
  const query = params.toString()
  const [draft, setDraft] = useState(() => Object.fromEntries(params))
  useEffect(() => { setDraft(Object.fromEntries(new URLSearchParams(query))) }, [query])
  const [data, setData] = useState(null), [products, setProducts] = useState([])
  const [loading, setLoading] = useState(true), [error, setError] = useState(''), [retry, setRetry] = useState(0)
  const [productError, setProductError] = useState('')
  useEffect(() => { let current = true; listProducts().then(rows => { if (current) setProducts(rows.filter(p => p.type === 'academy')) }).catch(() => { if (current) setProductError('Academy product filters are unavailable. You can still use the other filters.') }); return () => { current = false } }, [])
  useEffect(() => {
    const controller = new AbortController()
    setLoading(true); setError('')
    const search = new URLSearchParams(query); search.set('limit', '25')
    getEvaluations(search, controller.signal).then(setData).catch(e => { if (e.name !== 'AbortError') setError(e.message) }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [query, retry])
  function change(event) {
    const { name, value } = event.target
    setDraft(current => ({ ...current, [name]: value }))
  }
  function apply(event) {
    event.preventDefault()
    const next = new URLSearchParams()
    for (const [key, value] of new FormData(event.currentTarget)) if (value) next.set(key, value)
    setParams(next)
  }
  function page(offset) { const next = new URLSearchParams(params); next.set('offset', String(offset)); setParams(next) }
  const filters = [
    ['enrollment_status', 'Enrollment status', ['active', 'pending', 'completed', 'withdrawn']],
    ['state', 'Evaluation state', ['not_started', 'in_progress', 'passed', 'failed', 'reward_pending']],
    ['payment_state', 'Evaluation payment', ['none', 'pending', 'paid', 'failed', 'refunded']],
  ]
  return <div className="finance-page evaluation-page">
    <header className="finance-page-header"><div><p className="evaluation-eyebrow">Operations / Academy</p><h1>Evaluations</h1><p>Paid course milestones, evaluation progress and optional Academy completion.</p></div></header>
    <section className="finance-registry" aria-label="Academy evaluations registry">
      {productError && <p role="alert">{productError}</p>}
      <form className="finance-filters evaluation-filters" onSubmit={apply}>
        <label>Student search<input name="search" onChange={change} value={draft.search || ''} placeholder="Name, email or phone" /></label>
        {filters.map(([name, title, options]) => <label key={name}>{title}<select name={name} onChange={change} value={draft[name] || ''}><option value="">All</option>{options.map(o => <option key={o} value={o}>{label(o)}</option>)}</select></label>)}
        <label>Opportunity availability<select name="available" onChange={change} value={draft.available || ''}><option value="">All</option><option value="true">Available now</option><option value="false">Not available now</option></select></label>
        <label>Early completion<select name="early_completion_eligible" onChange={change} value={draft.early_completion_eligible || ''}><option value="">All</option><option value="true">Eligible</option><option value="false">Not eligible</option></select></label>
        <label>Academy product<select name="product_id" onChange={change} value={draft.product_id || ''}><option value="">All Academy products</option>{products.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        <div className="finance-filter-actions"><button type="submit">Apply filters</button><button type="button" onClick={() => setParams({})}>Reset</button></div>
      </form>
      {loading ? <div className="finance-state" role="status">Loading Academy enrollments…</div> : error ? <div className="finance-state" role="alert"><h2>Unable to load evaluations</h2><p>{error}</p><button className="finance-retry" onClick={() => setRetry(n => n + 1)}>Try again</button></div> : !data?.items.length ? <div className="finance-state"><h2>{query ? 'No matching enrollments' : 'No Academy enrollments yet'}</h2><p>{query ? 'Try adjusting or clearing the filters.' : 'Academy enrollments will appear here.'}</p></div> : <>
        <div className="finance-table-wrap"><table className="finance-table"><caption className="evaluation-sr-only">One row per Academy enrollment</caption><thead><tr>{['Student / Academy', 'Cohort / Enrollment', 'Evaluation', 'Opportunity', 'Fee / Reward', 'Completion', 'Action'].map(h => <th scope="col" key={h}>{h}</th>)}</tr></thead><tbody>{data.items.map(row => <tr key={row.enrollment_id}>
          <td><div className="finance-identity"><strong>{row.student.full_name}</strong><span>{row.student.email}</span><span>{row.product.name}</span></div></td>
          <td>{row.cohort?.name || 'No cohort'}<p><span className={`finance-status ${row.status}`}>{label(row.status)}</span></p></td>
          <td><div className="finance-identity"><Progress row={row} /></div></td><td><Opportunity row={row} /></td>
          <td>Fee: {label(row.payment_state)}<p>Reward: {label(row.reward_state)}</p></td>
          <td>{row.completed ? 'Academy completed' : row.early_completion_eligible ? 'Early completion available' : row.normal_completion_eligible ? 'Normal completion available' : 'Not yet eligible'}</td>
          <td><Link className="finance-manage" to={`/admin/enrollments/${row.enrollment_id}/evaluation`}>Manage Evaluation<span className="evaluation-sr-only"> for {row.student.full_name}</span></Link></td>
        </tr>)}</tbody></table></div>
        <div className="finance-mobile-list">{data.items.map(row => <article key={row.enrollment_id} className="finance-mobile-card"><header><div className="finance-identity"><h2>{row.student.full_name}</h2><span>{row.student.email}</span><span>{row.product.name}</span></div><span className={`finance-status ${row.status}`}>{label(row.status)}</span></header><dl><div><dt>Cohort</dt><dd>{row.cohort?.name || 'No cohort'}</dd></div><div><dt>Evaluation</dt><dd><Progress row={row} /></dd></div><div><dt>Opportunity</dt><dd><Opportunity row={row} /></dd></div><div><dt>Evaluation fee / Reward</dt><dd>{label(row.payment_state)} / {label(row.reward_state)}</dd></div><div><dt>Completion</dt><dd>{row.completed ? 'Academy completed' : row.early_completion_eligible ? 'Early completion available' : row.normal_completion_eligible ? 'Normal completion available' : 'Not yet eligible'}</dd></div></dl><Link className="finance-manage" to={`/admin/enrollments/${row.enrollment_id}/evaluation`}>Manage Evaluation</Link></article>)}</div>
      </>}
      {!loading && !error && data && <nav className="finance-pagination" aria-label="Evaluation pages"><span>{data.total} enrollments · Page {Math.floor(data.offset / 25) + 1}</span><div><button disabled={data.offset === 0} onClick={() => page(Math.max(0, data.offset - 25))}>Previous</button><button disabled={data.offset + 25 >= data.total} onClick={() => page(data.offset + 25)}>Next</button></div></nav>}
    </section>
  </div>
}
