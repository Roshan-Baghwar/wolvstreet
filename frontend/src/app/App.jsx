import { Routes, Route, Navigate } from 'react-router-dom'
import AdminLayout from '../components/Layout/AdminLayout'
import Dashboard from '../pages/admin/Dashboard'
import Students from '../pages/admin/Students'
import Leads from '../pages/admin/Leads'
import Cohorts from '../pages/admin/Cohorts'
import Products from '../pages/admin/Products'
import Enrollments from '../pages/admin/Enrollments'
import StudentDetails from '../pages/admin/StudentDetails'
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
          <Route path="students/:studentId" element={<StudentDetails />} />
          <Route path="leads" element={<Leads />} />
          <Route path="cohorts" element={<Cohorts />} />
          <Route path="products" element={<Products />} />
          <Route path="enrollments" element={<Enrollments />} />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/login" replace />} />
    </Routes>
  )
}

export default AppRouter
