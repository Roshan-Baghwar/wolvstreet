import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import FinanceNav from '../../components/Finance/FinanceNav'
import { getFinanceSubscriptions } from '../../api/finance'
import { listProducts } from '../../api/products'
import './Finance.css'

const initialFilters = { search: '', status: '', product_id: '', due_within_days: '', billing_date_passed: '' }
const labels = { active: 'Active', past_due: 'Past Due', cancelled: 'Cancelled' }
const money = (value) => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' }).format(Number(value))
const date = (value) => value ? new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium' }).format(new Date(`${value}T00:00:00`)) : '—'
const dateTime = (value) => value ? new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC' }).format(new Date(value)) : 'No successful payment'

function SubscriptionCard({ row }) { return <article className="finance-mobile-card"><header><div className="finance-identity"><strong>{row.student.full_name}</strong><span>{row.product.name}</span></div><span className={`finance-status ${row.status}`}>{labels[row.status]}</span></header><dl><div><dt>Next billing</dt><dd>{date(row.next_billing_date)}{row.billing_date_passed && row.status !== 'past_due' && <span className="finance-warning">Billing date passed</span>}</dd></div><div><dt>Enrollment fee</dt><dd>{money(row.enrollment.fee_amount)}</dd></div><div><dt>Current product price</dt><dd>{money(row.product.current_price)}</dd></div><div><dt>Last successful payment</dt><dd>{row.last_successful_payment_amount ? `${money(row.last_successful_payment_amount)} · ${dateTime(row.last_successful_payment_at)}` : 'None'}</dd></div></dl><Link className="finance-manage" to={`/admin/students/${row.student.id}`}>Manage Student</Link></article> }

export default function FinanceSubscriptions() {
  const request = useRef(0)
  const [filters, setFilters] = useState(initialFilters), [applied, setApplied] = useState(initialFilters)
  const [rows, setRows] = useState([]), [products, setProducts] = useState([])
  const [loading, setLoading] = useState(true), [error, setError] = useState('')
  async function load(next = applied) { const id = ++request.current; setLoading(true); setError(''); try { const [data, productRows] = await Promise.all([getFinanceSubscriptions(next), products.length ? Promise.resolve(products) : listProducts()]); if (id !== request.current) return; setRows(data); setProducts(productRows) } catch (requestError) { if (id === request.current) setError(requestError.message || 'Unable to load subscriptions.') } finally { if (id === request.current) setLoading(false) } }
  useEffect(() => {
    const sequence = request
    const id = ++request.current
    let current = true
    Promise.all([getFinanceSubscriptions(initialFilters), listProducts()])
      .then(([data, productRows]) => { if (current && id === request.current) { setRows(data); setProducts(productRows) } })
      .catch((requestError) => { if (current && id === request.current) setError(requestError.message || 'Unable to load subscriptions.') })
      .finally(() => { if (current && id === request.current) setLoading(false) })
    return () => { current = false; sequence.current++ }
  }, [])
  function update(event) { setFilters((current) => ({ ...current, [event.target.name]: event.target.value })) }
  function apply(event) { event.preventDefault(); setApplied(filters); load(filters) }
  function reset() { setFilters(initialFilters); setApplied(initialFilters); load(initialFilters) }
  const filtered = Object.values(applied).some(Boolean)
  return <div className="finance-page"><header className="finance-page-header"><div><span className="page-kicker">FINANCE</span><h2>Subscriptions</h2><p>Recurring enrollment status and billing dates.</p></div></header><FinanceNav /><p className="finance-date-note">Payment times use UTC. Billing dates and due filters use India-local calendar days.</p>{error && <div className="finance-alert" role="alert">{error} <button className="finance-retry" onClick={() => load()} type="button">Retry</button></div>}<section className="finance-registry" aria-busy={loading}><form className="finance-filters" onSubmit={apply}><label>Search student<input name="search" value={filters.search} onChange={update} placeholder="Name, email, or phone" /></label><label>Status<select name="status" value={filters.status} onChange={update}><option value="">All statuses</option>{Object.entries(labels).map(([value,label]) => <option value={value} key={value}>{label}</option>)}</select></label><label>Product<select name="product_id" value={filters.product_id} onChange={update}><option value="">All products</option>{products.map((product) => <option value={product.id} key={product.id}>{product.name}</option>)}</select></label><label>Due within<select name="due_within_days" value={filters.due_within_days} onChange={update}><option value="">Any date</option><option value="7">7 days</option><option value="30">30 days</option><option value="90">90 days</option></select></label><label>Billing date<select name="billing_date_passed" value={filters.billing_date_passed} onChange={update}><option value="">Any</option><option value="true">Billing date passed</option><option value="false">Not passed</option></select></label><div className="finance-filter-actions"><button type="submit">Apply</button><button type="button" onClick={reset}>Reset</button></div></form>
      {loading ? <div className="finance-state" role="status">Loading subscriptions...</div> : error ? null : rows.length === 0 ? <div className="finance-state"><h3>{filtered ? 'No matching subscriptions' : 'No subscriptions yet'}</h3><p>{filtered ? 'Adjust or reset the current filters.' : 'Recurring subscriptions will appear here.'}</p></div> : <><div className="finance-table-wrap"><table className="finance-table"><thead><tr><th scope="col">Student</th><th scope="col">Product</th><th scope="col">Status</th><th scope="col">Next billing</th><th scope="col">Enrollment fee</th><th scope="col">Current product price</th><th scope="col">Last successful payment</th><th scope="col">Action</th></tr></thead><tbody>{rows.map((row) => <tr key={row.id}><td><div className="finance-identity"><strong>{row.student.full_name}</strong><span>{row.student.email}</span></div></td><td>{row.product.name}</td><td><span className={`finance-status ${row.status}`}>{labels[row.status]}</span></td><td>{date(row.next_billing_date)}{row.billing_date_passed && row.status !== 'past_due' && <span className="finance-warning">Billing date passed</span>}</td><td>{money(row.enrollment.fee_amount)}</td><td>{money(row.product.current_price)}</td><td>{row.last_successful_payment_amount ? <div className="finance-reference"><strong>{money(row.last_successful_payment_amount)}</strong><span>{dateTime(row.last_successful_payment_at)}</span></div> : 'None'}</td><td><Link className="finance-manage" to={`/admin/students/${row.student.id}`}>Manage Student</Link></td></tr>)}</tbody></table></div><div className="finance-mobile-list">{rows.map((row) => <SubscriptionCard row={row} key={row.id} />)}</div></>}
    </section></div>
}
