import { useCallback, useEffect, useRef, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { getDashboardOperations } from '../../api/dashboard'
import Sidebar from '../Sidebar/Sidebar'
import Header from '../Header/Header'
import './AdminLayout.css'

function AdminLayout() {
  const { pathname } = useLocation()
  const request = useRef(0)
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

  const closeSidebar = () => {
    setSidebarOpen(false)
  }

  return (
    <div className="admin-layout">
      <Sidebar
        isOpen={sidebarOpen}
        onClose={closeSidebar}
      />

      <div className="admin-main">
        <Header
          onMenuClick={() => setSidebarOpen(true)}
          notifications={operations?.notifications || []}
          notificationsLoading={operationsLoading}
          notificationsError={operationsError}
          onRetryNotifications={loadOperations}
        />

        <main className="admin-content">
          <Outlet context={{ operations, operationsLoading, operationsError }} />
        </main>
      </div>

      {sidebarOpen && (
        <button
          type="button"
          className="sidebar-backdrop"
          aria-label="Close navigation"
          onClick={closeSidebar}
        />
      )}
    </div>
  )
}

export default AdminLayout
