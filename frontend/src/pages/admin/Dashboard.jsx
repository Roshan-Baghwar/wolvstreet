import { useEffect, useState } from 'react'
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

const statDefinitions = [
  { label: 'Students', key: 'students', meta: 'Total registered', icon: Users },
  { label: 'Leads', key: 'active_leads', meta: 'Active prospects', icon: BookOpen },
  { label: 'Active Enrollments', key: 'active_enrollments', meta: 'Currently enrolled', icon: GraduationCap },
  { label: 'Enrollment Payments', key: 'payments_this_month', meta: 'Paid this UTC month · excludes evaluation fees', icon: CreditCard },
  { label: 'Subscriptions', key: 'active_subscriptions', meta: 'Active subscriptions', icon: CalendarDays },
  { label: 'Academy Collections', key: 'academy_gross_collections_this_month', meta: 'Gross paid amount · UTC month', icon: IndianRupee },
  { label: 'Lab Collections', key: 'lab_gross_collections_this_month', meta: 'Gross paid amount · UTC month', icon: IndianRupee },
  { label: 'Pending Billing Orders', key: 'pending_billing_orders', meta: 'Not included in collections', icon: CreditCard },
  { label: 'Finance Review', key: 'finance_review_required', meta: 'Unclassified historical records', icon: CreditCard },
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
  const { operations, operationsLoading, operationsError } = useOutletContext()
  const [summary, setSummary] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let isCurrent = true

    async function loadSummary() {
      try {
        const data = await getDashboardSummary()
        if (isCurrent) setSummary(data)
      } catch (requestError) {
        if (isCurrent) {
          setError(requestError.message || 'Unable to load dashboard summary.')
        }
      } finally {
        if (isCurrent) setIsLoading(false)
      }
    }

    loadSummary()

    return () => {
      isCurrent = false
    }
  }, [])

  return (
    <div className="dashboard">
      <div className="page-intro">
        <div>
          <span className="page-kicker">ACADEMY OPERATIONS</span>
          <h2>Overview</h2>
        </div>
      </div>

      {error && (
        <div className="dashboard-error" role="alert">
          Dashboard summary could not be loaded. {error}
        </div>
      )}

      <section className="stats-grid">
        {statDefinitions.map((stat) => {
          const Icon = stat.icon

          return (
            <article className="stat-card" key={stat.label}>
              <div className="stat-card-top">
                <span className="stat-label">{stat.label}</span>
                <span className="stat-icon">
                  <Icon size={17} strokeWidth={1.7} />
                </span>
              </div>

              <strong className="stat-value" aria-busy={isLoading}>
                {isLoading ? (
                  <span className="stat-value-placeholder" aria-label="Loading" />
                ) : (
                  formatStatValue(stat, summary)
                )}
              </strong>

              <span className="stat-meta">{stat.meta}</span>
            </article>
          )
        })}
      </section>

      <section className="academy-lifecycle-counts" aria-label="Academy lifecycle counts">
        <h3>Academy course lifecycle</h3>
        <div>{[
          ['Pending activation', 'pending_activation'],
          ['Active within term', 'active_within_term'],
          ['Completion due', 'completion_due'],
          ['Completed', 'completed'],
          ['Withdrawn', 'withdrawn'],
          ['Reconciliation required', 'reconciliation_required'],
        ].map(([label, key]) => <article key={key}><span>{label}</span><strong aria-busy={isLoading}>{isLoading ? '--' : summary?.academy_lifecycle?.[key] ?? '--'}</strong></article>)}</div>
      </section>

      <section className="dashboard-grid">
        <article className="dashboard-panel">
          <div className="panel-header">
            <div>
              <h3>Recent Activity</h3>
              <p>Latest Academy activity will appear here.</p>
            </div>
          </div>

          {operationsLoading ? (
            <div className="activity-state" role="status">Loading recent activity...</div>
          ) : operationsError ? (
            <div className="activity-state activity-error" role="alert">Recent activity could not be loaded. {operationsError}</div>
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

        <article className="dashboard-panel">
          <div className="panel-header">
            <div>
              <h3>Quick Actions</h3>
              <p>Common administrative operations.</p>
            </div>
          </div>

          <div className="quick-actions">
            <Link to="/admin/students?action=create">Add Student</Link>
            <Link to="/admin/cohorts?action=create">Create Cohort</Link>
            <Link to="/admin/products?action=create">Create Product</Link>
            <Link to="/admin/enrollments">View Enrollments</Link>
          </div>
        </article>
      </section>
    </div>
  )
}

export default Dashboard
