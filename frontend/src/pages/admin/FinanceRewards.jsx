import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import FinanceNav from '../../components/Finance/FinanceNav'
import { getFinanceRewards } from '../../api/finance'
import { listProducts } from '../../api/products'
import './Finance.css'

const initialFilters = { search: '', state: '', product_id: '', received_from: '', received_to: '', disbursed_from: '', disbursed_to: '' }
const labels = { awaiting_receipt: 'Awaiting Receipt', ready_to_disburse: 'Ready to Disburse', disbursed: 'Disbursed' }
const money = (value) => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' }).format(Number(value))
const dateTime = (value) => value ? new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC' }).format(new Date(value)) : '—'

function RewardCard({ row }) { return <article className="finance-mobile-card"><header><div className="finance-identity"><strong>{row.student.full_name}</strong><span>{row.product.name} · Cycle {row.cycle_number}</span></div><span className={`finance-status ${row.state}`}>{labels[row.state]}</span></header><dl><div><dt>Student amount</dt><dd>{money(row.amount_to_student)}</dd></div><div><dt>Retained amount</dt><dd>{money(row.amount_retained_by_wolvstreet)}</dd></div><div><dt>Received</dt><dd>{dateTime(row.received_at)}</dd></div><div><dt>Disbursed</dt><dd>{dateTime(row.paid_to_student_at)}</dd></div></dl><Link className="finance-manage" to={`/admin/enrollments/${row.enrollment_id}/evaluation`}>Manage Evaluation</Link></article> }

export default function FinanceRewards() {
  const request = useRef(0)
  const [filters, setFilters] = useState(initialFilters), [applied, setApplied] = useState(initialFilters)
  const [rows, setRows] = useState([]), [products, setProducts] = useState([])
  const [loading, setLoading] = useState(true), [error, setError] = useState('')
  async function load(next = applied) { const id = ++request.current; setLoading(true); setError(''); try { const [data, productRows] = await Promise.all([getFinanceRewards(next), products.length ? Promise.resolve(products) : listProducts()]); if (id !== request.current) return; setRows(data); setProducts(productRows) } catch (requestError) { if (id === request.current) setError(requestError.message || 'Unable to load rewards.') } finally { if (id === request.current) setLoading(false) } }
  useEffect(() => {
    const sequence = request
    const id = ++request.current
    let current = true
    Promise.all([getFinanceRewards(initialFilters), listProducts()])
      .then(([data, productRows]) => { if (current && id === request.current) { setRows(data); setProducts(productRows) } })
      .catch((requestError) => { if (current && id === request.current) setError(requestError.message || 'Unable to load rewards.') })
      .finally(() => { if (current && id === request.current) setLoading(false) })
    return () => { current = false; sequence.current++ }
  }, [])
  function update(event) { setFilters((current) => ({ ...current, [event.target.name]: event.target.value })) }
  function apply(event) { event.preventDefault(); setApplied(filters); load(filters) }
  function reset() { setFilters(initialFilters); setApplied(initialFilters); load(initialFilters) }
  const filtered = Object.values(applied).some(Boolean)
  return <div className="finance-page"><header className="finance-page-header"><div><span className="page-kicker">FINANCE</span><h2>Rewards</h2><p>Evaluation-linked reward receipts and disbursement state.</p></div></header><FinanceNav /><p className="finance-date-note">Dates and times use UTC. Date filters include the entire selected UTC day.</p>{error && <div className="finance-alert" role="alert">{error} <button className="finance-retry" onClick={() => load()} type="button">Retry</button></div>}<section className="finance-registry" aria-busy={loading}><form className="finance-filters" onSubmit={apply}><label>Search student<input name="search" value={filters.search} onChange={update} placeholder="Name, email, or phone" /></label><label>State<select name="state" value={filters.state} onChange={update}><option value="">All states</option>{Object.entries(labels).map(([value,label]) => <option value={value} key={value}>{label}</option>)}</select></label><label>Product<select name="product_id" value={filters.product_id} onChange={update}><option value="">All products</option>{products.map((product) => <option value={product.id} key={product.id}>{product.name}</option>)}</select></label><label>Received from<input type="date" name="received_from" value={filters.received_from} onChange={update} /></label><label>Received to<input type="date" name="received_to" value={filters.received_to} onChange={update} /></label><label>Disbursed from<input type="date" name="disbursed_from" value={filters.disbursed_from} onChange={update} /></label><label>Disbursed to<input type="date" name="disbursed_to" value={filters.disbursed_to} onChange={update} /></label><div className="finance-filter-actions"><button type="submit">Apply</button><button type="button" onClick={reset}>Reset</button></div></form>
      {loading ? <div className="finance-state" role="status">Loading rewards...</div> : error ? null : rows.length === 0 ? <div className="finance-state"><h3>{filtered ? 'No matching rewards' : 'No rewards yet'}</h3><p>{filtered ? 'Adjust or reset the current filters.' : 'Evaluation rewards will appear here.'}</p></div> : <><div className="finance-table-wrap"><table className="finance-table"><thead><tr><th scope="col">Student</th><th scope="col">Product</th><th scope="col">Cycle</th><th scope="col">Student amount</th><th scope="col">Retained amount</th><th scope="col">State</th><th scope="col">Received</th><th scope="col">Disbursed</th><th scope="col">Action</th></tr></thead><tbody>{rows.map((row) => <tr key={row.id}><td><div className="finance-identity"><strong>{row.student.full_name}</strong><span>{row.student.email}</span></div></td><td>{row.product.name}</td><td>{row.cycle_number}</td><td>{money(row.amount_to_student)}</td><td>{money(row.amount_retained_by_wolvstreet)}</td><td><span className={`finance-status ${row.state}`}>{labels[row.state]}</span></td><td>{dateTime(row.received_at)}</td><td>{dateTime(row.paid_to_student_at)}</td><td><Link className="finance-manage" to={`/admin/enrollments/${row.enrollment_id}/evaluation`}>Manage Evaluation</Link></td></tr>)}</tbody></table></div><div className="finance-mobile-list">{rows.map((row) => <RewardCard row={row} key={row.id} />)}</div></>}
    </section></div>
}
