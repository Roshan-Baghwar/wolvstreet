import { LayoutDashboard, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { useAuth } from '../../auth/AuthContext'
import './Sidebar.css'

// V2 admin areas (Academy, then Lab) add their groups here when built.
const navigationGroups = [
  {
    title: 'Overview',
    items: [
      {
        label: 'Dashboard',
        path: '/admin',
        icon: LayoutDashboard,
      },
    ],
  },
]

function Sidebar({ isOpen, onClose }) {
  const { pathname } = useLocation()
  const { admin } = useAuth()
  const [mobile, setMobile] = useState(() => window.matchMedia('(max-width: 760px)').matches)
  useEffect(() => {
    const media = window.matchMedia('(max-width: 760px)')
    const update = () => setMobile(media.matches)
    media.addEventListener('change', update)
    return () => media.removeEventListener('change', update)
  }, [])
  const adminName = admin?.full_name?.trim() || 'Administrator'
  const adminInitial = adminName.charAt(0).toUpperCase() || 'A'

  return (
    <aside
      id="admin-navigation"
      className={`admin-sidebar ${isOpen ? 'open' : ''}`}
      aria-label="WOLVSTREET admin navigation"
      inert={mobile && !isOpen}
      aria-hidden={mobile && !isOpen ? true : undefined}
    >
      <div className="sidebar-brand">
        <div className="brand-mark">W</div>

        <div className="brand-copy">
          <div className="brand-name admin-wordmark">WOLVSTREET.</div>
          <div className="brand-product">Admin console</div>
        </div>

        <button
          type="button"
          className="sidebar-close"
          aria-label="Close navigation"
          onClick={onClose}
        >
          <X size={19} strokeWidth={1.8} />
        </button>
      </div>

      <nav className="sidebar-nav">
        {navigationGroups.map((group) => (
          <div className="sidebar-group" key={group.title}>
            <div className="sidebar-section-title">
              {group.title}
            </div>

            <div className="sidebar-group-items">
              {group.items.map((item) => {
                const Icon = item.icon
                const isActive = pathname === item.path || (item.path !== '/admin' && pathname.startsWith(item.path + '/'))

                return (
                  <Link
                    key={item.path}
                    to={item.path}
                    aria-label={`${group.title}: ${item.label}`}
                    title={`${group.title}: ${item.label}`}
                    aria-current={isActive ? 'page' : undefined}
                    onClick={onClose}
                    className={`sidebar-link ${isActive ? 'active' : ''}`}
                  >
                    <Icon
                      className="sidebar-link-icon"
                      size={17}
                      strokeWidth={1.8}
                      aria-hidden="true"
                    />

                    <span>{item.label}</span>
                  </Link>
                )
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="sidebar-footer">
        <div className="sidebar-user">
          <div className="user-avatar">{adminInitial}</div>

          <div className="user-copy">
            <div className="user-name">{adminName}</div>
            <div className="user-role">Administrator</div>
          </div>
        </div>
      </div>
    </aside>
  )
}

export default Sidebar
