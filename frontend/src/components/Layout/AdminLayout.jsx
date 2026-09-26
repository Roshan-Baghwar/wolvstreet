import { useEffect, useRef, useState } from 'react'
import { Outlet } from 'react-router-dom'
import Sidebar from '../Sidebar/Sidebar'
import Header from '../Header/Header'
import './AdminLayout.css'

// No notification source exists until V2 domains provide one; the header
// renders its empty state.
const NO_NOTIFICATIONS = []

function AdminLayout() {
  const menuButtonRef = useRef(null)
  const [sidebarOpen, setSidebarOpen] = useState(false)

  const closeSidebar = (restoreFocus = false) => {
    setSidebarOpen(false)
    if (restoreFocus) requestAnimationFrame(() => menuButtonRef.current?.focus())
  }

  useEffect(() => {
    if (!sidebarOpen) return undefined
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    const handleEscape = (event) => {
      if (event.key === 'Escape') closeSidebar(true)
    }
    document.addEventListener('keydown', handleEscape)
    return () => {
      document.body.style.overflow = previousOverflow
      document.removeEventListener('keydown', handleEscape)
    }
  }, [sidebarOpen])

  return (
    <div className="admin-layout">
      <a className="admin-skip-link" href="#admin-main-content">Skip to main content</a>
      <Sidebar
        isOpen={sidebarOpen}
        onClose={() => closeSidebar(true)}
      />

      <div className="admin-main" inert={sidebarOpen ? true : undefined}>
        <Header
          onMenuClick={() => setSidebarOpen(true)}
          menuButtonRef={menuButtonRef}
          menuOpen={sidebarOpen}
          notifications={NO_NOTIFICATIONS}
          notificationsLoading={false}
          notificationsError=""
        />

        <main className="admin-content" id="admin-main-content" tabIndex="-1">
          <Outlet />
        </main>
      </div>

      {sidebarOpen && (
        <button
          type="button"
          className="sidebar-backdrop"
          aria-label="Close navigation"
          onClick={() => closeSidebar(true)}
        />
      )}
    </div>
  )
}

export default AdminLayout
