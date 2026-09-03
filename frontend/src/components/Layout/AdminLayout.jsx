import { useCallback, useEffect, useState } from 'react'
import { Outlet } from 'react-router-dom'
import { getDashboardOperations } from '../../api/dashboard'
import Sidebar from '../Sidebar/Sidebar'
import Header from '../Header/Header'
import './AdminLayout.css'

function AdminLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [operations, setOperations] = useState(null)
  const [operationsLoading, setOperationsLoading] = useState(true)
  const [operationsError, setOperationsError] = useState('')

  const loadOperations = useCallback(async () => {
    setOperationsLoading(true)
    setOperationsError('')
    try {
      setOperations(await getDashboardOperations())
    } catch (requestError) {
      setOperationsError(requestError.message || 'Unable to load operational updates.')
    } finally {
      setOperationsLoading(false)
    }
  }, [])

  useEffect(() => {
    loadOperations()
  }, [loadOperations])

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
