import { useEffect, useRef, useState } from 'react'
import { AlertCircle, Bell, ChevronRight, LogOut, Menu } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'
import { useAuth } from '../../auth/AuthContext'
import './Header.css'

const routeTitles = [
  [/^\/admin\/?$/, 'Dashboard'],
  [/^\/admin\/students\//, 'Student workspace'],
  [/^\/admin\/students/, 'Students'],
  [/^\/admin\/leads/, 'Leads'],
  [/^\/admin\/appointments/, 'Appointments'],
  [/^\/admin\/cohorts/, 'Cohorts'],
  [/^\/admin\/products/, 'Products'],
  [/^\/admin\/enrollments\/.+\/evaluation/, 'Legacy history'],
  [/^\/admin\/enrollments/, 'Enrollments'],
  [/^\/admin\/consent-templates/, 'Consent templates'],
  [/^\/admin\/archives/, 'Archived Records'],
  [/^\/admin\/finance/, 'Finance'],
  [/^\/admin\/payments/, 'Collections'],
  [/^\/admin\/subscriptions/, 'Subscriptions'],
  [/^\/admin\/operations/, 'Operations'],
  [/^\/admin\/attendance\//, 'Attendance'],
  [/^\/admin\/attendance/, 'Attendance'],
  [/^\/admin\/sessions\//, 'Session workspace'],
  [/^\/admin\/sessions/, 'Sessions'],
]

function Header({ onMenuClick, menuButtonRef, menuOpen, notifications, notificationsLoading, notificationsError, onRetryNotifications }) {
  const { pathname } = useLocation()
  const pageTitle = routeTitles.find(([pattern]) => pattern.test(pathname))?.[1] || 'Admin console'
  const { admin, logout } = useAuth()
  const [profileOpen, setProfileOpen] = useState(false)
  const [notificationsOpen, setNotificationsOpen] = useState(false)
  const avatarRef = useRef(null)
  const logoutRef = useRef(null)
  useEffect(() => { if (profileOpen) logoutRef.current?.focus() }, [profileOpen])
  const profileRef = useRef(null)
  const notificationsRef = useRef(null)
  const bellRef = useRef(null)
  const firstNotificationRef = useRef(null)
  const adminName = admin?.full_name?.trim() || 'Administrator'
  const adminInitial = adminName.charAt(0).toUpperCase() || 'A'

  useEffect(() => {
    function handlePointerDown(event) {
      if (profileRef.current && !profileRef.current.contains(event.target)) {
        setProfileOpen(false)
      }
      if (notificationsRef.current && !notificationsRef.current.contains(event.target)) {
        setNotificationsOpen(false)
      }
    }

    function handleKeyDown(event) {
      if (event.key === 'Escape') {
        if (profileOpen) avatarRef.current?.focus()
        setProfileOpen(false)
        if (notificationsOpen) {
          setNotificationsOpen(false)
          bellRef.current?.focus()
        }
      }
    }

    document.addEventListener('mousedown', handlePointerDown)
    document.addEventListener('keydown', handleKeyDown)

    return () => {
      document.removeEventListener('mousedown', handlePointerDown)
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [notificationsOpen, profileOpen])

  useEffect(() => {
    if (notificationsOpen) requestAnimationFrame(() => firstNotificationRef.current?.focus())
  }, [notificationsOpen, profileOpen])

  const notificationCount = notifications.length
  const notificationLabel = notificationsLoading
    ? 'Notifications, loading'
    : notificationsError
      ? 'Notifications unavailable'
      : notificationCount
        ? `Notifications, ${notificationCount} ${notificationCount === 1 ? 'item needs' : 'items need'} attention`
        : 'Notifications, nothing needs attention'

  function closeNotifications() {
    setNotificationsOpen(false)
    requestAnimationFrame(() => bellRef.current?.focus())
  }

  function handleLogout() {
    setProfileOpen(false)
    logout()
  }

  return (
    <header className="admin-header">
      <div className="header-left">
        <button
          ref={menuButtonRef}
          type="button"
          className="mobile-menu-button"
          aria-label="Open navigation"
          aria-controls="admin-navigation"
          aria-expanded={menuOpen}
          onClick={onMenuClick}
        >
          <Menu size={21} strokeWidth={1.8} />
        </button>

        <div className="header-heading">
          <div className="header-eyebrow admin-wordmark">
            WOLVSTREET.
          </div>

          <h1>{pageTitle}</h1>
        </div>
      </div>

      <div className="header-actions">
        <div className="header-status">
          <span>Operations console</span>
        </div>

        <div className="header-notifications" ref={notificationsRef}>
          <button
            ref={bellRef}
            type="button"
            className="notification-button"
            aria-label={notificationLabel}
            aria-haspopup="dialog"
            aria-expanded={notificationsOpen}
            aria-controls="notification-panel"
            onClick={() => {
              setProfileOpen(false)
              setNotificationsOpen((open) => !open)
            }}
          >
            <span className="notification-icon-wrap">
              <Bell size={18} strokeWidth={1.8} />
              {!notificationsLoading && !notificationsError && notificationCount > 0 && (
                <span className="notification-badge" aria-hidden="true">{notificationCount > 99 ? '99+' : notificationCount}</span>
              )}
            </span>
          </button>

          {notificationsOpen && (
            <section id="notification-panel" className="notification-panel" role="dialog" aria-modal="false" aria-labelledby="notification-title">
              <header>
                <div><span>ACADEMY OPERATIONS</span><h2 id="notification-title">Items needing attention</h2></div>
                <button ref={notificationCount || notificationsLoading || notificationsError ? undefined : firstNotificationRef} type="button" onClick={closeNotifications} aria-label="Close notifications">×</button>
              </header>
              <div className="notification-panel-content">
                {notificationsLoading ? (
                  <p ref={firstNotificationRef} tabIndex="-1" className="notification-state" role="status">Loading notifications...</p>
                ) : notificationsError ? (
                  <div ref={firstNotificationRef} tabIndex="-1" className="notification-state notification-error">
                    <AlertCircle size={20} aria-hidden="true" />
                    <strong>Notifications unavailable</strong>
                    <p>{notificationsError}</p>
                    <button type="button" onClick={onRetryNotifications}>Retry</button>
                  </div>
                ) : notificationCount === 0 ? (
                  <div className="notification-state notification-empty"><Bell size={20} aria-hidden="true" /><strong>Nothing needs attention</strong><p>Operational alerts will appear here.</p></div>
                ) : (
                  <div className="notification-list">
                    {notifications.map((notification, index) => (
                      <Link ref={index === 0 ? firstNotificationRef : undefined} key={notification.key} to={notification.destination} onClick={closeNotifications}>
                        <span className={`notification-tone ${notification.tone}`} aria-hidden="true" />
                        <span>{notification.message}</span>
                        <ChevronRight size={16} aria-hidden="true" />
                      </Link>
                    ))}
                  </div>
                )}
              </div>
            </section>
          )}
        </div>

        <div className="header-profile" ref={profileRef}>
          <button
            type="button"
            className="header-avatar"
            aria-label="Administrator profile"
            ref={avatarRef}
            aria-controls="profile-panel"
            aria-expanded={profileOpen}
            onClick={() => { setNotificationsOpen(false); setProfileOpen((open) => !open) }}
          >
            {adminInitial}
          </button>

          {profileOpen && (
            <div className="profile-menu" id="profile-panel">
              <div className="profile-menu-identity">
                <strong>{adminName}</strong>
                <span>{admin?.email}</span>
              </div>

              <button ref={logoutRef} type="button" onClick={handleLogout}>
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
