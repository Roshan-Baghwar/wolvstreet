import { useEffect, useMemo, useState } from 'react'
import { ChevronRight, FileCheck2, RotateCw, Search, Users } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { getCohorts } from '../../api/cohorts'
import { getEnrollmentManagement } from '../../api/enrollments'
import { listProducts } from '../../api/products'
import './Enrollments.css'

const STATUS_OPTIONS = [['', 'All statuses'], ['pending', 'Pending'], ['active', 'Active'], ['completed', 'Completed'], ['withdrawn', 'Withdrawn']]
const STATUS_LABELS = { pending: 'Pending', active: 'Active', completed: 'Completed', withdrawn: 'Withdrawn' }
const PAYMENT_LABELS = { unpaid: 'Unpaid', pending: 'Pending', paid: 'Paid', failed: 'Failed', refunded: 'Refunded' }
const PRODUCT_TYPE_LABELS = { academy: 'Academy', lab: 'WOLVS Lab', wolvs_floor: 'WOLVS Floor' }

function productTypeLabel(value) {
  return PRODUCT_TYPE_LABELS[value] || `Unknown (${value})`
}

function formatMoney(value) {
  const amount = Number(value)
  return Number.isFinite(amount) ? new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 }).format(amount) : '—'
}

function formatDate(value) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : new Intl.DateTimeFormat('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }).format(date)
}

function RegistryRow({ enrollment, onManage, mobile = false }) {
  const paymentStatus = enrollment.payment_summary.status || 'unpaid'
  const consent = enrollment.consent_progress
  if (mobile) return <article className="enrollment-mobile-card">
    <header><div><strong>{enrollment.student.full_name}</strong><a href={`mailto:${enrollment.student.email}`}>{enrollment.student.email}</a></div><span className={`registry-status enrollment-${enrollment.status}`}>{STATUS_LABELS[enrollment.status]}</span></header>
    <dl><div><dt>Product</dt><dd>{enrollment.product.name} · {productTypeLabel(enrollment.product.type)}</dd></div><div><dt>Cohort</dt><dd>{enrollment.cohort ? `${enrollment.cohort.name} · ${enrollment.cohort.city}` : 'No cohort'}</dd></div><div><dt>Consents</dt><dd className={consent.complete ? 'consents-complete' : 'consents-incomplete'}>{enrollment.product.type === 'lab' ? 'Lab terms pending' : `${consent.recorded_count} / ${consent.required_count} ${consent.complete ? 'Complete' : 'Recorded'}`}</dd></div><div><dt>Payment</dt><dd><span className={`registry-status payment-${paymentStatus}`}>{enrollment.product.type === 'lab' ? 'Batch 4B pending' : PAYMENT_LABELS[paymentStatus]}</span></dd></div><div><dt>Fee</dt><dd>{formatMoney(enrollment.fee_amount)}</dd></div><div><dt>Enrolled</dt><dd>{formatDate(enrollment.enrolled_at)}</dd></div></dl>
    <button type="button" onClick={() => onManage(enrollment.student.id)}>Open enrollment workspace <ChevronRight size={15} /></button>
  </article>

  return <tr>
    <td><div className="registry-student"><strong>{enrollment.student.full_name}</strong><span>{enrollment.student.email}</span></div></td>
    <td><div className="registry-product"><strong>{enrollment.product.name}</strong><span>{productTypeLabel(enrollment.product.type)}</span>{!enrollment.product.is_active && <span>Retired</span>}</div></td>
    <td>{enrollment.cohort ? <div className="registry-cohort"><strong>{enrollment.cohort.name}</strong><span>{enrollment.cohort.city}</span></div> : <span className="muted-value">No cohort</span>}</td>
    <td><span className={`registry-status enrollment-${enrollment.status}`}>{STATUS_LABELS[enrollment.status]}</span></td>
    <td><span className={consent.complete ? 'consents-complete' : 'consents-incomplete'}>{enrollment.product.type === 'lab' ? 'Terms pending' : `${consent.recorded_count} / ${consent.required_count}`}</span></td>
    <td><span className={`registry-status payment-${paymentStatus}`}>{enrollment.product.type === 'lab' ? 'Batch 4B pending' : PAYMENT_LABELS[paymentStatus]}</span></td>
    <td>{formatMoney(enrollment.fee_amount)}</td><td>{formatDate(enrollment.enrolled_at)}</td>
    <td><button type="button" className="manage-enrollment admin-button admin-button--quiet" onClick={() => onManage(enrollment.student.id)}>Open workspace <ChevronRight size={14} /></button></td>
  </tr>
}

export default function Enrollments() {
  const navigate = useNavigate()
  const [enrollments, setEnrollments] = useState([])
  const [products, setProducts] = useState([])
  const [cohorts, setCohorts] = useState([])
  const [filters, setFilters] = useState({ search: '', status: '', product_id: '', cohort_id: '' })
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')

  function loadRegistry() {
    setIsLoading(true); setError('')
    Promise.all([getEnrollmentManagement(), listProducts(), getCohorts()])
      .then(([rows, productRows, cohortRows]) => { setEnrollments(rows); setProducts(productRows); setCohorts(cohortRows) })
      .catch((requestError) => setError(requestError.message || 'Unable to load enrollments.'))
      .finally(() => setIsLoading(false))
  }

  useEffect(() => { loadRegistry() }, [])

  const visibleEnrollments = useMemo(() => {
    const search = filters.search.trim().toLowerCase()
    return enrollments.filter((enrollment) => (
      (!filters.status || enrollment.status === filters.status)
      && (!filters.product_id || enrollment.product.id === filters.product_id)
      && (!filters.cohort_id || enrollment.cohort?.id === filters.cohort_id)
      && (!search || [enrollment.student.full_name, enrollment.student.email, enrollment.student.phone].some((value) => value.toLowerCase().includes(search)))
    ))
  }, [enrollments, filters])

  const counts = Object.fromEntries(['pending', 'active', 'completed', 'withdrawn'].map((status) => [status, enrollments.filter((item) => item.status === status).length]))
  const hasFilters = Object.values(filters).some(Boolean)
  function updateFilter(event) { setFilters((current) => ({ ...current, [event.target.name]: event.target.value })) }
  function clearFilters() { setFilters({ search: '', status: '', product_id: '', cohort_id: '' }) }

  return <div className="enrollments-page admin-page core-page">
    <header className="enrollments-page-header admin-page-header"><div><span className="page-kicker admin-page-kicker">ENROLLMENT MANAGEMENT</span><h2 className="admin-page-title">Enrollments</h2><p className="admin-page-description">Review Academy and WOLVS Lab enrollments; preserved Floor history is read-only.</p></div><button className="admin-button" type="button" onClick={() => navigate('/admin/students')}>Create from student workspace</button></header>
    <section className="enrollment-summary" aria-label="Enrollment counts"><div><span>Total</span><strong>{enrollments.length}</strong></div>{['pending', 'active', 'completed', 'withdrawn'].map((status) => <div key={status}><span>{STATUS_LABELS[status]}</span><strong>{counts[status]}</strong></div>)}</section>
    {error && <div className="registry-alert admin-alert admin-alert--error" role="alert"><span>{error}</span><button className="admin-button admin-button--secondary" type="button" onClick={loadRegistry}><RotateCw size={14} /> Retry</button></div>}
    <section className="enrollment-registry admin-data-surface" aria-busy={isLoading}>
      <div className="registry-filters admin-filter-toolbar">
        <label className="registry-search"><span>Search</span><div><Search size={16} /><input type="search" name="search" value={filters.search} onChange={updateFilter} placeholder="Name, email, or phone" disabled={isLoading || !enrollments.length} /></div></label>
        <label><span>Status</span><select name="status" value={filters.status} onChange={updateFilter} disabled={isLoading || !enrollments.length}>{STATUS_OPTIONS.map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select></label>
        <label><span>Product</span><select name="product_id" value={filters.product_id} onChange={updateFilter} disabled={isLoading || !products.length}><option value="">All products</option>{products.map((product) => <option value={product.id} key={product.id}>{product.name}</option>)}</select></label>
        <label><span>Cohort</span><select name="cohort_id" value={filters.cohort_id} onChange={updateFilter} disabled={isLoading || !cohorts.length}><option value="">All cohorts</option>{cohorts.map((cohort) => <option value={cohort.id} key={cohort.id}>{cohort.name} · {cohort.city}</option>)}</select></label>
        <button type="button" className="clear-filters" onClick={clearFilters} disabled={!hasFilters}>Reset</button>
      </div>
      {isLoading ? <div className="registry-loading" role="status">Loading enrollment registry...</div> : error ? null : enrollments.length === 0 ? <div className="registry-empty"><Users size={28} /><h3>No enrollments yet</h3><p>Enrollments are created from an individual student’s workspace.</p><button type="button" onClick={() => navigate('/admin/students')}>Go to Students</button></div> : visibleEnrollments.length === 0 ? <div className="registry-empty"><Search size={27} /><h3>No matching enrollments</h3><p>Adjust or reset the current filters.</p><button type="button" onClick={clearFilters}>Reset filters</button></div> : <>
        <div className="enrollment-table-wrap admin-table-scroll" tabIndex="0" role="region" aria-label="Enrollments table"><table className="enrollment-table admin-record-table"><caption className="visually-hidden">Unified enrollment registry</caption><thead><tr><th>Student</th><th>Product</th><th>Cohort</th><th>Status</th><th>Consents</th><th>Payment</th><th>Fee</th><th>Enrolled</th><th><span className="visually-hidden">Action</span></th></tr></thead><tbody>{visibleEnrollments.map((enrollment) => <RegistryRow enrollment={enrollment} onManage={(studentId) => navigate(`/admin/students/${studentId}`)} key={enrollment.id} />)}</tbody></table></div>
        <div className="enrollment-mobile-list">{visibleEnrollments.map((enrollment) => <RegistryRow enrollment={enrollment} onManage={(studentId) => navigate(`/admin/students/${studentId}`)} mobile key={enrollment.id} />)}</div>
      </>}
      {!isLoading && !error && enrollments.length > 0 && <footer className="registry-count"><FileCheck2 size={14} /> Showing {visibleEnrollments.length} of {enrollments.length} enrollments</footer>}
    </section>
  </div>
}
