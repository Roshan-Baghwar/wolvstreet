import { Routes, Route, Navigate } from 'react-router-dom'
import AdminLayout from '../components/Layout/AdminLayout'
import Dashboard from '../pages/admin/Dashboard'

function AppRouter() {
  return (
    <Routes>
      <Route path="/admin" element={<AdminLayout />}>
        <Route index element={<Dashboard />} />
      </Route>

      <Route path="*" element={<Navigate to="/admin" replace />} />
    </Routes>
  )
}

export default AppRouter
