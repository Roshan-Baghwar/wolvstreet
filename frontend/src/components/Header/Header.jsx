import { Bell, Menu } from 'lucide-react'
import './Header.css'

function Header({ onMenuClick }) {
  return (
    <header className="admin-header">
      <div className="header-left">
        <button
          type="button"
          className="mobile-menu-button"
          aria-label="Open navigation"
          onClick={onMenuClick}
        >
          <Menu size={21} strokeWidth={1.8} />
        </button>

        <div className="header-heading">
          <div className="header-eyebrow">
            WOLVS ACADEMY
          </div>

          <h1>Admin Dashboard</h1>
        </div>
      </div>

      <div className="header-actions">
        <div className="header-status">
          <span
            className="status-dot"
            aria-hidden="true"
          />

          <span>System Operational</span>
        </div>

        <button
          type="button"
          className="notification-button"
          aria-label="Notifications"
        >
          <Bell size={18} strokeWidth={1.8} />
          <span className="notification-indicator" />
        </button>

        <button
          type="button"
          className="header-avatar"
          aria-label="Administrator profile"
        >
          A
        </button>
      </div>
    </header>
  )
}

export default Header