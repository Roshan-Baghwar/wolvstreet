import { useEffect, useState } from 'react'
import {
  Award,
  BookOpen,
  CalendarDays,
  CreditCard,
  GraduationCap,
  IndianRupee,
  ShieldCheck,
  Users,
} from 'lucide-react'
import { getDashboardSummary } from '../../api/dashboard'
import './Dashboard.css'

const statDefinitions = [
  { label: 'Students', key: 'students', meta: 'Total registered', icon: Users },
  { label: 'Leads', key: 'active_leads', meta: 'Active prospects', icon: BookOpen },
  { label: 'Active Enrollments', key: 'active_enrollments', meta: 'Currently enrolled', icon: GraduationCap },
  { label: 'Payments', key: 'payments_this_month', meta: 'This month', icon: CreditCard },
  { label: 'Subscriptions', key: 'active_subscriptions', meta: 'Active subscriptions', icon: CalendarDays },
  { label: 'Evaluations', key: 'open_evaluations', meta: 'Open evaluations', icon: ShieldCheck },
  { label: 'Rewards', key: 'rewards_ready_to_disburse', meta: 'Ready to disburse', icon: Award },
  { label: 'Revenue', key: 'revenue_this_month', meta: 'This month', icon: IndianRupee },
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

  if (stat.key === 'revenue_this_month') {
    return inrFormatter.format(Number(value))
  }

  return value.toLocaleString('en-IN')
}

function Dashboard() {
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

      <section className="dashboard-grid">
        <article className="dashboard-panel">
          <div className="panel-header">
            <div>
              <h3>Recent Activity</h3>
              <p>Latest Academy activity will appear here.</p>
            </div>
          </div>

          <div className="empty-state">
            <span className="empty-state-icon">
              <CalendarDays size={25} strokeWidth={1.5} />
            </span>
            <strong>No activity yet</strong>
            <p>
              Activity data will be connected to the backend.
            </p>
          </div>
        </article>

        <article className="dashboard-panel">
          <div className="panel-header">
            <div>
              <h3>Quick Actions</h3>
              <p>Common administrative operations.</p>
            </div>
          </div>

          <div className="quick-actions">
            <button type="button">Add Student</button>
            <button type="button">Create Cohort</button>
            <button type="button">Create Product</button>
            <button type="button">View Payments</button>
          </div>
        </article>
      </section>
    </div>
  )
}

export default Dashboard
