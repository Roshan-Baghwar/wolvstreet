import { Navigate, Route, Routes } from 'react-router-dom'
import { ENVIRONMENTS } from '../content/site'
import AdminLayout from '../layouts/AdminLayout'
import AppLayout from '../layouts/AppLayout'
import SiteLayout from '../layouts/SiteLayout'
import About from '../pages/About'
import Academy from '../pages/Academy'
import AcademyEvent from '../pages/AcademyEvent'
import Access from '../pages/Access'
import AdminEventDetail from '../pages/admin/AdminEventDetail'
import { AdminEventCreate, AdminEventEdit } from '../pages/admin/AdminEventForm'
import AdminEvents from '../pages/admin/AdminEvents'
import { AdminNotFound } from '../pages/admin/AdminParts'
import Account from '../pages/app/Account'
import CheckEmail from '../pages/app/CheckEmail'
import EventRegistration from '../pages/app/EventRegistration'
import Register from '../pages/app/Register'
import SignIn from '../pages/app/SignIn'
import Verify from '../pages/app/Verify'
import EnvironmentPage from '../pages/EnvironmentPage'
import Home from '../pages/Home'
import NotFound from '../pages/NotFound'
import RequireSession from '../session/RequireSession'

// The public site (SiteLayout) and the application host's pages (AppLayout,
// app.wolvstreet.com) are one build. Which host serves which paths is a
// hosting rule, not something the app detects.
export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route path="/auth/sign-in" element={<SignIn />} />
        <Route path="/auth/register" element={<Register />} />
        <Route path="/auth/check-email" element={<CheckEmail />} />
        <Route path="/auth/verify" element={<Verify />} />
        <Route path="/account" element={<RequireSession><Account /></RequireSession>} />
        <Route path="/my-academy/register/:slug" element={<EventRegistration />} />
        <Route path="/admin" element={<AdminLayout />}>
          <Route index element={<Navigate to="/admin/academy/events" replace />} />
          <Route path="academy/events" element={<AdminEvents />} />
          <Route path="academy/events/new" element={<AdminEventCreate />} />
          <Route path="academy/events/:eventId" element={<AdminEventDetail />} />
          <Route path="academy/events/:eventId/edit" element={<AdminEventEdit />} />
          <Route path="*" element={<AdminNotFound />} />
        </Route>
      </Route>
      <Route element={<SiteLayout />}>
        <Route index element={<Home />} />
        <Route path="/academy" element={<Academy />} />
        <Route path="/academy/events/:slug" element={<AcademyEvent />} />
        {ENVIRONMENTS.filter(item => item.id !== 'academy').map(item => <Route key={item.id} path={item.path} element={<EnvironmentPage id={item.id} />} />)}
        <Route path="/about" element={<About />} />
        <Route path="/access" element={<Access />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
