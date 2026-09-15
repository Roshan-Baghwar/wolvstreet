import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import FinanceNav from '../../components/Finance/FinanceNav'
import { getFinanceCollections } from '../../api/finance'
import { listProducts } from '../../api/products'
import './Finance.css'

const initialFilters = { search: '', status: '', source: '', category: '', product_id: '', paid_from: '', paid_to: '' }
const labels = { pending: 'Pending', paid: 'Paid', failed: 'Failed', refunded: 'Refunded', manual: 'Manual', gateway_link: 'Gateway Link', academy_course_fee: 'Academy course fee', lab_initial_membership: 'Lab initial membership', lab_membership_renewal: 'Lab membership renewal', legacy_evaluation: 'Legacy evaluation', legacy_unclassified: 'Legacy unclassified', other_unclassified: 'Other / unclassified' }
function money(value, currency) { try { return new Intl.NumberFormat('en-IN', { style: 'currency', currency }).format(Number(value)) } catch { return `${currency} ${value}` } }
function dateTime(value) { return value ? new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC' }).format(new Date(value)) : 'Not recorded' }

function PaymentCard({ row }) {
  return <article className="finance-mobile-card"><header><div className="finance-identity"><strong>{row.student.full_name}</strong><span>{row.product.name}</span></div><span className={`finance-status ${row.status}`}>{labels[row.status]}</span></header><dl>
    <div><dt>Category</dt><dd>{labels[row.financial_category] || row.financial_category}</dd></div>
    <div><dt>Amount</dt><dd>{money(row.amount, row.currency)}</dd></div><div><dt>Source</dt><dd>{labels[row.source]}</dd></div>
    <div><dt>Paid at</dt><dd>{dateTime(row.paid_at)}</dd></div><div><dt>Reference</dt><dd>{row.gateway_ref || row.gateway_payment_id || row.gateway_order_id || '—'}</dd></div>
  </dl>{row.consent_warning && <span className="finance-warning">Consent warning recorded</span>}<Link className="finance-manage" to={`/admin/students/${row.student.id}`}>Manage Student</Link></article>
}

export default function FinancePayments() {
  const request = useRef(0)
  const [filters, setFilters] = useState(initialFilters)
  const [applied, setApplied] = useState(initialFilters)
  const [page, setPage] = useState({ items: [], total: 0, limit: 50, offset: 0 })
  const [products, setProducts] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  async function load(next = applied, offset = page.offset) { const id = ++request.current; setLoading(true); setError(''); try { const [data, productRows] = await Promise.all([getFinanceCollections({ ...next, limit: 50, offset }), products.length ? Promise.resolve(products) : listProducts()]); if (id !== request.current) return; setPage(data); setProducts(productRows) } catch (requestError) { if (id === request.current) setError(requestError.message || 'Unable to load payments.') } finally { if (id === request.current) setLoading(false) } }
  useEffect(() => {
    const sequence = request
    const id = ++request.current
    let current = true
    Promise.all([getFinanceCollections({ ...initialFilters, limit: 50, offset: 0 }), listProducts()])
      .then(([data, productRows]) => { if (current && id === request.current) { setPage(data); setProducts(productRows) } })
      .catch((requestError) => { if (current && id === request.current) setError(requestError.message || 'Unable to load payments.') })
      .finally(() => { if (current && id === request.current) setLoading(false) })
    return () => { current = false; sequence.current++ }
  }, [])
  function update(event) { setFilters((current) => ({ ...current, [event.target.name]: event.target.value })) }
  function apply(event) { event.preventDefault(); setApplied(filters); load(filters, 0) }
  function reset() { setFilters(initialFilters); setApplied(initialFilters); load(initialFilters, 0) }
  const filtered = Object.values(applied).some(Boolean)
  return <div className="finance-page"><header className="finance-page-header"><div><span className="page-kicker">FINANCE</span><h2>Collections</h2><p>Academy, Lab, legacy evaluation, and unclassified payment records. Settled totals use the authoritative paid timestamp.</p></div></header><FinanceNav /><p className="finance-date-note">Dates and times use UTC. Pending billing orders are operational obligations and are not collected amounts.</p>
    {error && <div className="finance-alert" role="alert">{error} <button className="finance-retry" onClick={() => load()} type="button">Retry</button></div>}
    <section className="finance-registry" aria-busy={loading}><form className="finance-filters" onSubmit={apply}>
      <label>Search student<input name="search" value={filters.search} onChange={update} placeholder="Name, email, or phone" /></label>
      <label>Category<select name="category" value={filters.category} onChange={update}><option value="">All categories</option>{['academy_course_fee','lab_initial_membership','lab_membership_renewal','legacy_evaluation','legacy_unclassified','other_unclassified'].map(value => <option value={value} key={value}>{labels[value]}</option>)}</select></label>
      <label>Status<select name="status" value={filters.status} onChange={update}><option value="">All statuses</option>{['pending','paid','failed','refunded'].map((value) => <option key={value} value={value}>{labels[value]}</option>)}</select></label>
      <label>Source<select name="source" value={filters.source} onChange={update}><option value="">All sources</option><option value="manual">Manual</option><option value="gateway_link">Gateway Link</option></select></label>
      <label>Product<select name="product_id" value={filters.product_id} onChange={update}><option value="">All products</option>{products.map((product) => <option key={product.id} value={product.id}>{product.name}</option>)}</select></label>
      <label>Paid from<input type="date" name="paid_from" value={filters.paid_from} onChange={update} /></label><label>Paid to<input type="date" name="paid_to" value={filters.paid_to} onChange={update} /></label>
      <div className="finance-filter-actions"><button type="submit">Apply</button><button type="button" onClick={reset}>Reset</button></div>
    </form>
    {loading ? <div className="finance-state" role="status">Loading payments...</div> : error ? null : page.items.length === 0 ? <div className="finance-state"><h3>{filtered ? 'No matching payments' : 'No payment records yet'}</h3><p>{filtered ? 'Adjust or reset the current filters.' : 'Payment attempts will appear here.'}</p></div> : <>
      <div className="finance-table-wrap"><table className="finance-table"><thead><tr><th scope="col">Student</th><th scope="col">Product</th><th scope="col">Category</th><th scope="col">Amount</th><th scope="col">Status</th><th scope="col">Source</th><th scope="col">Paid at</th><th scope="col">Action</th></tr></thead><tbody>{page.items.map((row) => <tr key={`${row.record_kind}:${row.id}`}><td><div className="finance-identity"><strong>{row.student.full_name}</strong><span>{row.student.email}</span></div></td><td><div className="finance-product"><strong>{row.product.name}</strong><span>{row.product.type.replaceAll('_',' ')}</span></div></td><td>{labels[row.financial_category] || row.financial_category}{row.requires_review && <span className="finance-warning">Review required</span>}</td><td>{money(row.amount, row.currency)}</td><td><span className={`finance-status ${row.status}`}>{labels[row.status]}</span></td><td>{labels[row.source]}</td><td>{dateTime(row.paid_at)}</td><td><Link className="finance-manage" to={`/admin/students/${row.student.id}`}>Manage Student</Link></td></tr>)}</tbody></table></div>
      <div className="finance-mobile-list">{page.items.map((row) => <PaymentCard row={row} key={row.id} />)}</div>
    </>}
    {!loading && !error && <footer className="finance-pagination"><span>{page.total} payment {page.total === 1 ? 'record' : 'records'} · Paid records appear first by paid date; unpaid records are not chronological.</span><div><button type="button" disabled={loading || page.offset === 0} onClick={() => load(applied, Math.max(0, page.offset - page.limit))}>Previous</button><button type="button" disabled={loading || page.offset + page.limit >= page.total} onClick={() => load(applied, page.offset + page.limit)}>Next</button></div></footer>}
    </section></div>
}
