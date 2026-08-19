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
import './Dashboard.css'

const stats = [
  {
    label: 'Students',
    value: '42',
    meta: 'Total registered',
    icon: Users,
  },
  {
    label: 'Leads',
    value: '18',
    meta: 'Active prospects',
    icon: BookOpen,
  },
  {
    label: 'Active Enrollments',
    value: '31',
    meta: 'Currently enrolled',
    icon: GraduationCap,
  },
  {
    label: 'Payments',
    value: '12',
    meta: 'This month',
    icon: CreditCard,
  },
  {
    label: 'Subscriptions',
    value: '24',
    meta: 'Active subscriptions',
    icon: CalendarDays,
  },
  {
    label: 'Evaluations',
    value: '11',
    meta: 'Pending review',
    icon: ShieldCheck,
  },
  {
    label: 'Rewards',
    value: '7',
    meta: 'Ready to disburse',
    icon: Award,
  },
  {
    label: 'Revenue',
    value: '₹1.84L',
    meta: 'This month',
    icon: IndianRupee,
  },
]

function Dashboard() {
  return (
    <div className="dashboard">
      <div className="page-intro">
        <div>
          <span className="page-kicker">ACADEMY OPERATIONS</span>

          <h2>Overview</h2>
          
        </div>
      </div>

      <section className="stats-grid">
        {stats.map((stat) => {
          const Icon = stat.icon

          return (
            <article className="stat-card" key={stat.label}>
              <div className="stat-card-top">
                <span className="stat-label">{stat.label}</span>

                <span className="stat-icon">
                  <Icon size={17} strokeWidth={1.7} />
                </span>
              </div>

              <strong className="stat-value">{stat.value}</strong>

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