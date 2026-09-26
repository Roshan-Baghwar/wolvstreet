import { LayoutDashboard } from 'lucide-react'
import './Dashboard.css'

// Neutral admin landing page. The legacy Academy/Lab operations dashboard was
// retired in the Phase 2 clean-slate reset; V2 domain screens (Academy, then
// Lab) add their own sections and data sources here when they are built.
function Dashboard() {
  return (
    <div className="dashboard admin-page">
      <header className="admin-page-header">
        <div className="admin-page-title-block">
          <span className="admin-page-kicker">WOLVSTREET ADMIN</span>
          <h2 className="admin-page-title">Admin console</h2>
          <p className="admin-page-description">You are signed in as an administrator.</p>
        </div>
      </header>

      <section className="dashboard-panel admin-surface admin-section" aria-labelledby="dashboard-empty-title">
        <div className="empty-state">
          <span className="empty-state-icon" aria-hidden="true"><LayoutDashboard size={25} strokeWidth={1.5} /></span>
          <strong id="dashboard-empty-title">No administration areas yet</strong>
          <p>Academy and Lab administration will appear here as those products are built.</p>
        </div>
      </section>
    </div>
  )
}

export default Dashboard
