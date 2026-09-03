import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import FinanceNav from '../../components/Finance/FinanceNav'
import { getFinancePayments } from '../../api/finance'
import { listProducts } from '../../api/products'
import './Finance.css'

const initialFilters = { search: '', status: '', source: '', product_id: '', paid_from: '', paid_to: '' }
const labels = { pending: 'Pending', paid: 'Paid', failed: 'Failed', refunded: 'Refunded', manual: 'Manual', gateway_link: 'Gateway Link' }
function money(value, currency) { try { return new Intl.NumberFormat('en-IN', { style: 'currency', currency }).format(Number(value)) } catch { return `${currency} ${value}` } }
function dateTime(value) { return value ? new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value)) : 'Not recorded' }

function PaymentCard({ row }) {
  return <article className="finance-mobile-card"><header><div className="finance-identity"><strong>{row.student.full_name}</strong><span>{row.product.name}</span></div><span className={`finance-status ${row.status}`}>{labels[row.status]}</span></header><dl>
    <div><dt>Amount</dt><dd>{money(row.amount, row.currency)}</dd></div><div><dt>Source</dt><dd>{labels[row.source]}</dd></div>
    <div><dt>Paid at</dt><dd>{dateTime(row.paid_at)}</dd></div><div><dt>Reference</dt><dd>{row.gateway_ref || row.gateway_payment_id || row.gateway_order_id || '—'}</dd></div>
  </dl>{row.consent_warning && <span className="finance-warning">Consent warning recorded</span>}<Link className="finance-manage" to={`/admin/students/${row.student.id}`}>Manage Student</Link></article>
}

export default function FinancePayments() {
  const [filters, setFilters] = useState(initialFilters)
  const [applied, setApplied] = useState(initialFilters)
  const [page, setPage] = useState({ items: [], total: 0, limit: 50, offset: 0 })
  const [products, setProducts] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  async function load(next = applied, offset = page.offset) { setLoading(true); setError(''); try { const [data, productRows] = await Promise.all([getFinancePayments({ ...next, limit: 50, offset }), products.length ? Promise.resolve(products) : listProducts()]); setPage(data); setProducts(productRows) } catch (requestError) { setError(requestError.message || 'Unable to load payments.') } finally { setLoading(false) } }
  useEffect(() => {
    let current = true
    Promise.all([getFinancePayments({ ...initialFilters, limit: 50, offset: 0 }), listProducts()])
      .then(([data, productRows]) => { if (current) { setPage(data); setProducts(productRows) } })
      .catch((requestError) => { if (current) setError(requestError.message || 'Unable to load payments.') })
      .finally(() => { if (current) setLoading(false) })
    return () => { current = false }
  }, [])
  function update(event) { setFilters((current) => ({ ...current, [event.target.name]: event.target.value })) }
  function apply(event) { event.preventDefault(); setApplied(filters); load(filters, 0) }
  function reset() { setFilters(initialFilters); setApplied(initialFilters); load(initialFilters, 0) }
  const filtered = Object.values(applied).some(Boolean)
  return <div className="finance-page"><header className="finance-page-header"><div><span className="page-kicker">FINANCE</span><h2>Payments</h2><p>Individual payment records across enrollments.</p></div></header><FinanceNav />
    {error && <div className="finance-alert" role="alert">{error} <button className="finance-retry" onClick={() => load()} type="button">Retry</button></div>}
    <section className="finance-registry" aria-busy={loading}><form className="finance-filters" onSubmit={apply}>
      <label>Search student<input name="search" value={filters.search} onChange={update} placeholder="Name, email, or phone" /></label>
      <label>Status<select name="status" value={filters.status} onChange={update}><option value="">All statuses</option>{['pending','paid','failed','refunded'].map((value) => <option key={value} value={value}>{labels[value]}</option>)}</select></label>
      <label>Source<select name="source" value={filters.source} onChange={update}><option value="">All sources</option><option value="manual">Manual</option><option value="gateway_link">Gateway Link</option></select></label>
      <label>Product<select name="product_id" value={filters.product_id} onChange={update}><option value="">All products</option>{products.map((product) => <option key={product.id} value={product.id}>{product.name}</option>)}</select></label>
      <label>Paid from<input type="date" name="paid_from" value={filters.paid_from} onChange={update} /></label><label>Paid to<input type="date" name="paid_to" value={filters.paid_to} onChange={update} /></label>
      <div className="finance-filter-actions"><button type="submit">Apply</button><button type="button" onClick={reset}>Reset</button></div>
    </form>
    {loading ? <div className="finance-state" role="status">Loading payments...</div> : page.items.length === 0 ? <div className="finance-state"><h3>{filtered ? 'No matching payments' : 'No payment records yet'}</h3><p>{filtered ? 'Adjust or reset the current filters.' : 'Payment attempts will appear here.'}</p></div> : <>
      <div className="finance-table-wrap"><table className="finance-table"><thead><tr><th scope="col">Student</th><th scope="col">Product</th><th scope="col">Amount</th><th scope="col">Status</th><th scope="col">Source</th><th scope="col">Reference</th><th scope="col">Paid at</th><th scope="col">Action</th></tr></thead><tbody>{page.items.map((row) => <tr key={row.id}><td><div className="finance-identity"><strong>{row.student.full_name}</strong><span>{row.student.email}</span></div></td><td><div className="finance-product"><strong>{row.product.name}</strong><span>{row.product.type.replaceAll('_',' ')}</span></div></td><td>{money(row.amount, row.currency)}{row.consent_warning && <span className="finance-warning">Consent warning</span>}</td><td><span className={`finance-status ${row.status}`}>{labels[row.status]}</span></td><td>{labels[row.source]}</td><td><div className="finance-reference"><span>{row.gateway_ref || 'No manual reference'}</span><span>{row.gateway_payment_id || row.gateway_order_id || 'No gateway reference'}</span></div></td><td>{dateTime(row.paid_at)}</td><td><Link className="finance-manage" to={`/admin/students/${row.student.id}`}>Manage Student</Link></td></tr>)}</tbody></table></div>
      <div className="finance-mobile-list">{page.items.map((row) => <PaymentCard row={row} key={row.id} />)}</div>
    </>}
    <footer className="finance-pagination"><span>{page.total} payment {page.total === 1 ? 'record' : 'records'} · Paid records appear first by paid date; unpaid records are not chronological.</span><div><button type="button" disabled={loading || page.offset === 0} onClick={() => load(applied, Math.max(0, page.offset - page.limit))}>Previous</button><button type="button" disabled={loading || page.offset + page.limit >= page.total} onClick={() => load(applied, page.offset + page.limit)}>Next</button></div></footer>
    </section></div>
}
