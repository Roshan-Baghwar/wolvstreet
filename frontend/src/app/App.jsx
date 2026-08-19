import { Routes, Route, Navigate } from 'react-router-dom'
import AdminLayout from '../components/Layout/AdminLayout'
import Dashboard from '../pages/admin/Dashboard'
import Login from '../pages/auth/Login'

function AppRouter() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />

      <Route path="/admin" element={<AdminLayout />}>
        <Route index element={<Dashboard />} />
      </Route>

      <Route path="*" element={<Navigate to="/login" replace />} />
    </Routes>
  )
}

export default AppRouter