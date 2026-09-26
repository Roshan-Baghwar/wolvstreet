import { Routes, Route, Navigate, Link } from 'react-router-dom'
import AdminLayout from '../components/Layout/AdminLayout'
import Dashboard from '../pages/admin/Dashboard'
import Login from '../pages/auth/Login'
import ProtectedRoute from '../auth/ProtectedRoute'
import PublicLayout from '../pages/public/PublicLayout'
import Home from '../pages/public/Home'
import Academy from '../pages/public/Academy'
import Floor from '../pages/public/Floor'
import Mind from '../pages/public/Mind'
import Lab from '../pages/public/Lab'
import Desk from '../pages/public/Desk'
import Careers from '../pages/public/Careers'

import About from '../pages/public/About'
import Contact from '../pages/public/Contact'
import FAQ from '../pages/public/FAQ'
import LegalPage from '../pages/public/LegalPage'

function AppRouter() {
  return (
    <Routes>
      <Route element={<PublicLayout />}>
        <Route path="/" element={<Home />} />
        <Route path="/academy" element={<Academy />} />
        <Route path="/floor" element={<Floor />} />
        <Route path="/mind" element={<Mind />} />
        <Route path="/lab" element={<Lab />} />
        <Route path="/desk" element={<Desk />} />
        <Route path="/careers" element={<Careers />} />
        <Route path="/about" element={<About />} />
        <Route path="/contact" element={<Contact />} />
        <Route path="/faq" element={<FAQ />} />
        <Route path="/terms-and-conditions" element={<LegalPage policy="terms" />} />
        <Route path="/privacy-policy" element={<LegalPage policy="privacy" />} />
        <Route path="/refund-policy" element={<LegalPage policy="refund" />} />
        <Route path="/risk-disclosure" element={<LegalPage policy="risk" />} />
      </Route>
      <Route path="/login" element={<Login />} />

      <Route element={<ProtectedRoute />}>
        <Route path="/admin" element={<AdminLayout />}>
          <Route path="*" element={<section><h2>Page not found</h2><p>This Admin page does not exist.</p><Link to="/admin">Return to Dashboard</Link></section>} />
          <Route index element={<Dashboard />} />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/login" replace />} />
    </Routes>
  )
}

export default AppRouter
