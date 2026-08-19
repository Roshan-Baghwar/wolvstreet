import './Dashboard.css'

const stats = [
  { label: 'Students', value: '—' },
  { label: 'Leads', value: '—' },
  { label: 'Active Enrollments', value: '—' },
  { label: 'Payments', value: '—' },
  { label: 'Subscriptions', value: '—' },
  { label: 'Evaluations', value: '—' },
  { label: 'Rewards', value: '—' },
]

function Dashboard() {
  return (
    <div className="dashboard">
      <div className="page-intro">
        <div>
          <h2>Overview</h2>
          <p>
            Monitor WOLVS Academy operations from one place.
          </p>
        </div>
      </div>

      <section className="stats-grid">
        {stats.map((stat) => (
          <article className="stat-card" key={stat.label}>
            <span className="stat-label">{stat.label}</span>
            <strong className="stat-value">{stat.value}</strong>
          </article>
        ))}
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
            <span className="empty-state-icon">○</span>
            <strong>No activity yet</strong>
            <p>Activity data will be connected to the backend.</p>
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