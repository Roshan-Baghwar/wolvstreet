import { useCallback, useEffect, useRef, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { getDashboardOperations } from '../../api/dashboard'
import Sidebar from '../Sidebar/Sidebar'
import Header from '../Header/Header'
import './AdminLayout.css'

function AdminLayout() {
  const { pathname } = useLocation()
  const request = useRef(0)
  const menuButtonRef = useRef(null)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [operations, setOperations] = useState(null)
  const [operationsLoading, setOperationsLoading] = useState(true)
  const [operationsError, setOperationsError] = useState('')

  const loadOperations = useCallback(async () => {
    const id = ++request.current
    setOperationsLoading(true)
    setOperationsError('')
    try {
      const data = await getDashboardOperations()
      if (id === request.current) setOperations(data)
    } catch (requestError) {
      if (id === request.current) setOperationsError(requestError.message || 'Unable to load operational updates.')
    } finally {
      if (id === request.current) setOperationsLoading(false)
    }
  }, [])

  useEffect(() => {
    const sequence = request
    loadOperations()
    return () => { sequence.current++ }
  }, [loadOperations, pathname])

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
          notifications={operations?.notifications || []}
          notificationsLoading={operationsLoading}
          notificationsError={operationsError}
          onRetryNotifications={loadOperations}
        />

        <main className="admin-content" id="admin-main-content" tabIndex="-1">
          <Outlet context={{ operations, operationsLoading, operationsError, reloadOperations: loadOperations }} />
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
