import { Routes, Route, Navigate } from 'react-router-dom'
import AdminLayout from '../components/Layout/AdminLayout'
import Dashboard from '../pages/admin/Dashboard'
import Students from '../pages/admin/Students'
import Leads from '../pages/admin/Leads'
import Login from '../pages/auth/Login'
import ProtectedRoute from '../auth/ProtectedRoute'

function AppRouter() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />

      <Route element={<ProtectedRoute />}>
        <Route path="/admin" element={<AdminLayout />}>
          <Route index element={<Dashboard />} />
          <Route path="students" element={<Students />} />
          <Route path="leads" element={<Leads />} />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/login" replace />} />
    </Routes>
  )
}

export default AppRouter
