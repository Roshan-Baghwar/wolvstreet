import { Routes, Route, Navigate, Link } from 'react-router-dom'
import AdminLayout from '../components/Layout/AdminLayout'
import Dashboard from '../pages/admin/Dashboard'
import Students from '../pages/admin/Students'
import Leads from '../pages/admin/Leads'
import Appointments from '../pages/admin/Appointments'
import Cohorts from '../pages/admin/Cohorts'
import Products from '../pages/admin/Products'
import Enrollments from '../pages/admin/Enrollments'
import ConsentTemplates from '../pages/admin/ConsentTemplates'
import OperationsOverview from '../pages/admin/OperationsOverview'
import Sessions from '../pages/admin/Sessions'
import Attendance from '../pages/admin/Attendance'
import SessionDetails from '../pages/admin/SessionDetails'
import FinanceOverview from '../pages/admin/FinanceOverview'
import FinancePayments from '../pages/admin/FinancePayments'
import FinanceSubscriptions from '../pages/admin/FinanceSubscriptions'
import StudentDetails from '../pages/admin/StudentDetails'
import EvaluationLifecycle from '../pages/admin/EvaluationLifecycle'
import Archives from '../pages/admin/Archives'
import { useLocation } from 'react-router-dom'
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

function LegacyArchiveRedirect({ view }) {
  const location = useLocation()
  const query = new URLSearchParams(location.search)
  query.set('view', view)
  return <Navigate to={`/admin/archives?${query.toString()}`} replace />
}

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
          <Route path="students" element={<Students />} />
          <Route path="students/:studentId" element={<StudentDetails />} />
          <Route path="leads" element={<Leads />} />
          <Route path="appointments" element={<Appointments />} />
          <Route path="cohorts" element={<Cohorts />} />
          <Route path="products" element={<Products />} />
          <Route path="enrollments" element={<Enrollments />} />
          <Route path="consent-templates" element={<ConsentTemplates />} />
          <Route path="archives" element={<Archives />} />
          <Route path="evaluations" element={<LegacyArchiveRedirect view="evaluations" />} />
          <Route path="enrollments/:enrollmentId/evaluation" element={<EvaluationLifecycle />} />
          <Route path="operations" element={<OperationsOverview />} />
          <Route path="sessions" element={<Sessions />} />
          <Route path="attendance" element={<Attendance />} />
          <Route path="sessions/:sessionId" element={<SessionDetails />} />
          <Route path="finance" element={<FinanceOverview />} />
          <Route path="payments" element={<FinancePayments />} />
          <Route path="subscriptions" element={<FinanceSubscriptions />} />
          <Route path="rewards" element={<LegacyArchiveRedirect view="rewards" />} />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/login" replace />} />
    </Routes>
  )
}

export default AppRouter
