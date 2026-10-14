import { Navigate, Route, Routes } from 'react-router-dom'
import AdminLayout from '../../layouts/AdminLayout'
import AdminEventDetail from './AdminEventDetail'
import { AdminEventCreate, AdminEventEdit } from './AdminEventForm'
import AdminEvents from './AdminEvents'
import AdminIdentities from './AdminIdentities'
import { AdminNotFound } from './AdminParts'
import { AdminSessionCreate, AdminSessionEdit } from './AdminSessionForm'

// Every /admin route (Issue #106 Milestone B; identities, G-3B Issue #142),
// relative to /admin. App.jsx
// loads this module lazily, so the console, and the Temporal polyfill only
// it uses, stay out of the public site's entry chunk.
export default function AdminRoutes() {
  return (
    <Routes>
      <Route element={<AdminLayout />}>
        <Route index element={<Navigate to="/admin/academy/events" replace />} />
        <Route path="academy/events" element={<AdminEvents />} />
        <Route path="academy/events/new" element={<AdminEventCreate />} />
        <Route path="academy/events/:eventId" element={<AdminEventDetail />} />
        <Route path="academy/events/:eventId/edit" element={<AdminEventEdit />} />
        <Route path="academy/events/:eventId/sessions/new" element={<AdminSessionCreate />} />
        <Route path="academy/sessions/:sessionId/edit" element={<AdminSessionEdit />} />
        <Route path="identities" element={<AdminIdentities />} />
        <Route path="*" element={<AdminNotFound />} />
      </Route>
    </Routes>
  )
}
