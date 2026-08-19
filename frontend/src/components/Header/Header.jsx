import { useEffect, useRef, useState } from 'react'
import { Bell, LogOut, Menu } from 'lucide-react'
import { useAuth } from '../../auth/AuthContext'
import './Header.css'

function Header({ onMenuClick }) {
  const { admin, logout } = useAuth()
  const [profileOpen, setProfileOpen] = useState(false)
  const profileRef = useRef(null)
  const adminName = admin?.full_name?.trim() || 'Administrator'
  const adminInitial = adminName.charAt(0).toUpperCase() || 'A'

  useEffect(() => {
    function handlePointerDown(event) {
      if (profileRef.current && !profileRef.current.contains(event.target)) {
        setProfileOpen(false)
      }
    }

    function handleKeyDown(event) {
      if (event.key === 'Escape') setProfileOpen(false)
    }

    document.addEventListener('mousedown', handlePointerDown)
    document.addEventListener('keydown', handleKeyDown)

    return () => {
      document.removeEventListener('mousedown', handlePointerDown)
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [])

  function handleLogout() {
    setProfileOpen(false)
    logout()
  }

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

        <div className="header-profile" ref={profileRef}>
          <button
            type="button"
            className="header-avatar"
            aria-label="Administrator profile"
            aria-haspopup="menu"
            aria-expanded={profileOpen}
            onClick={() => setProfileOpen((open) => !open)}
          >
            {adminInitial}
          </button>

          {profileOpen && (
            <div className="profile-menu" role="menu">
              <div className="profile-menu-identity">
                <strong>{adminName}</strong>
                <span>{admin?.email}</span>
              </div>

              <button type="button" role="menuitem" onClick={handleLogout}>
                <LogOut size={15} strokeWidth={1.8} aria-hidden="true" />
                Logout
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}

export default Header
