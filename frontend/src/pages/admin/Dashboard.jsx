import { useCallback, useEffect, useState } from 'react'
import {
  BookOpen,
  CalendarDays,
  CreditCard,
  GraduationCap,
  IndianRupee,
  Users,
} from 'lucide-react'
import { Link, useOutletContext } from 'react-router-dom'
import { getDashboardSummary } from '../../api/dashboard'
import './Dashboard.css'

const operationsStats = [
  { label: 'Students', key: 'students', meta: 'Total registered', icon: Users },
  { label: 'Leads', key: 'active_leads', meta: 'Active prospects', icon: BookOpen },
  { label: 'Active Enrollments', key: 'active_enrollments', meta: 'Currently enrolled', icon: GraduationCap },
  { label: 'Subscriptions', key: 'active_subscriptions', meta: 'Active subscriptions', icon: CalendarDays },
]

const financeStats = [
  { label: 'Enrollment Payments', key: 'payments_this_month', meta: 'Paid this UTC month · excludes evaluation fees', icon: CreditCard, tone: 'neutral' },
  { label: 'Academy Gross Collections', key: 'academy_gross_collections_this_month', meta: 'Paid Academy orders · UTC month', icon: IndianRupee, tone: 'academy' },
  { label: 'Lab Gross Collections', key: 'lab_gross_collections_this_month', meta: 'Paid Lab membership orders · UTC month', icon: IndianRupee, tone: 'lab' },
  { label: 'Pending Billing Orders', key: 'pending_billing_orders', meta: 'Not included in collections', icon: CreditCard, tone: 'pending' },
  { label: 'Finance Review Required', key: 'finance_review_required', meta: 'Unclassified historical records', icon: CreditCard, tone: 'review' },
]

const inrFormatter = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 0,
})

function formatStatValue(stat, summary) {
  const value = summary?.[stat.key]

  if (value === undefined || value === null) {
    return '--'
  }

  if (stat.key.includes('gross_collections')) {
    return inrFormatter.format(Number(value))
  }

  return value.toLocaleString('en-IN')
}

function Dashboard() {
  const { operations, operationsLoading, operationsError, reloadOperations } = useOutletContext()
  const [summary, setSummary] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')

  const loadSummary = useCallback(async () => {
    setIsLoading(true)
    setError('')
    try {
      setSummary(await getDashboardSummary())
    } catch (requestError) {
      setError(requestError.message || 'Unable to load dashboard summary.')
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => { loadSummary() }, [loadSummary])

  function renderStats(definitions, className = '') {
    return definitions.map((stat) => {
      const Icon = stat.icon
      return (
        <article className={`stat-card admin-surface ${className}`} data-tone={stat.tone || 'neutral'} key={stat.label}>
          <div className="stat-card-top">
            <span className="stat-label">{stat.label}</span>
            <span className="stat-icon" aria-hidden="true"><Icon size={18} strokeWidth={1.7} /></span>
          </div>
          <strong className="stat-value" aria-busy={isLoading}>
            {isLoading ? <span className="stat-value-placeholder" aria-label="Loading" /> : formatStatValue(stat, summary)}
          </strong>
          <span className="stat-meta">{stat.meta}</span>
        </article>
      )
    })
  }

  const attentionItems = [
    ['Pending Academy activation', summary?.academy_lifecycle?.pending_activation, '/admin/enrollments'],
    ['Academy completion due', summary?.academy_lifecycle?.completion_due, '/admin/enrollments'],
    ['Finance review required', summary?.finance_review_required, '/admin/finance'],
    ['Academy reconciliation required', summary?.academy_lifecycle?.reconciliation_required, '/admin/operations'],
  ].filter(([, value]) => Number(value) > 0)

  return (
    <div className="dashboard admin-page">
      <header className="admin-page-header">
        <div className="admin-page-title-block">
          <span className="admin-page-kicker">WOLVSTREET OPERATIONS</span>
          <h2 className="admin-page-title">Operating overview</h2>
          <p className="admin-page-description">Monitor enrollment, collections and work requiring attention across Academy and WOLVS Lab.</p>
        </div>
        <button className="admin-button admin-button--secondary dashboard-refresh" type="button" onClick={() => { loadSummary(); reloadOperations() }} disabled={isLoading || operationsLoading}>Refresh overview</button>
      </header>

      {error && (
        <div className="dashboard-error" role="alert">
          <span><strong>Dashboard summary could not be loaded.</strong> {error}</span>
          <button className="admin-button admin-button--secondary" type="button" onClick={loadSummary}>Try again</button>
        </div>
      )}

      <section className="admin-section" aria-labelledby="operations-summary-title">
        <div className="admin-section-header"><div><h3 id="operations-summary-title">Operational summary</h3><p>Current people and membership counts.</p></div></div>
        <div className="stats-grid">{renderStats(operationsStats)}</div>
      </section>

      <section className="admin-section" aria-labelledby="finance-summary-title">
        <div className="admin-section-header"><div><h3 id="finance-summary-title">Billing and gross collections</h3><p>Purpose-aware operational totals. These figures are not revenue or profit.</p></div></div>
        <div className="stats-grid finance-stats-grid">{renderStats(financeStats, 'stat-card--finance')}</div>
      </section>

      <section className="academy-lifecycle-counts admin-surface admin-section" aria-label="Academy lifecycle counts">
        <div className="admin-section-header"><div><h3>Academy course lifecycle</h3><p>Authoritative enrollment-term states.</p></div></div>
        <div>{[
          ['Pending activation', 'pending_activation'],
          ['Active within term', 'active_within_term'],
          ['Completion due', 'completion_due'],
          ['Completed', 'completed'],
          ['Withdrawn', 'withdrawn'],
          ['Reconciliation required', 'reconciliation_required'],
        ].map(([label, key]) => <article key={key}><span>{label}</span><strong aria-busy={isLoading}>{isLoading ? '--' : summary?.academy_lifecycle?.[key] ?? '--'}</strong></article>)}</div>
      </section>

      <section className="dashboard-grid admin-section">
        <article className="dashboard-panel admin-surface">
          <div className="panel-header">
            <div>
              <h3>Recent Activity</h3>
              <p>Latest operational activity across supported products.</p>
            </div>
          </div>

          {operationsLoading ? (
            <div className="activity-state" role="status">Loading recent activity...</div>
          ) : operationsError ? (
            <div className="activity-state activity-error" role="alert"><strong>Recent activity could not be loaded.</strong><span>{operationsError}</span><button className="admin-button admin-button--secondary" type="button" onClick={reloadOperations}>Try again</button></div>
          ) : operations?.recent_activity?.length ? (
            <div className="activity-list">
              {operations.recent_activity.map((activity, index) => (
                <Link to={activity.destination} key={`${activity.type}-${activity.timestamp}-${index}`}>
                  <span className="activity-marker" aria-hidden="true" />
                  <span className="activity-copy"><strong>{activity.title}</strong><span>{activity.context}</span></span>
                  <time dateTime={activity.timestamp}>{new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }).format(new Date(activity.timestamp))}</time>
                </Link>
              ))}
            </div>
          ) : (
            <div className="empty-state">
              <span className="empty-state-icon"><CalendarDays size={25} strokeWidth={1.5} /></span>
              <strong>No recent activity yet</strong>
              <p>New Academy activity will appear here.</p>
            </div>
          )}
        </article>

        <article className="dashboard-panel admin-surface">
          <div className="panel-header">
            <div>
              <h3>Quick Actions</h3>
              <p>Common administrative operations.</p>
            </div>
          </div>

          <div className="quick-actions">
            <Link className="admin-button admin-button--secondary" to="/admin/students?action=create">Add Student</Link>
            <Link className="admin-button admin-button--secondary" to="/admin/cohorts?action=create">Create Cohort</Link>
            <Link className="admin-button admin-button--secondary" to="/admin/products?action=create">Create Product</Link>
            <Link className="admin-button admin-button--secondary" to="/admin/enrollments">View Enrollments</Link>
          </div>

          <section className="needs-attention" aria-labelledby="needs-attention-title">
            <div className="needs-attention-header"><h4 id="needs-attention-title">Needs Attention</h4></div>
            {isLoading ? <p className="needs-attention-state">Checking current work...</p> : attentionItems.length ? (
              <ul>
                {attentionItems.map(([label, value, destination]) => <li key={label}><Link to={destination}><span>{label}</span><strong>{value.toLocaleString('en-IN')}</strong></Link></li>)}
              </ul>
            ) : <p className="needs-attention-state">Nothing currently needs attention.</p>}
          </section>
        </article>
      </section>
    </div>
  )
}

export default Dashboard
