import { lazy, Suspense } from 'react'
import { Route, Routes } from 'react-router-dom'
import { ENVIRONMENTS } from '../content/site'
import AccessLayout from '../layouts/AccessLayout'
import AppLayout from '../layouts/AppLayout'
import SiteLayout from '../layouts/SiteLayout'
import About from '../pages/About'
import Academy from '../pages/Academy'
import AcademyEvent from '../pages/AcademyEvent'
import Access from '../pages/Access'
import Account from '../pages/app/Account'
import ChangePassword from '../pages/app/ChangePassword'
import CheckEmail from '../pages/app/CheckEmail'
import EventRegistration from '../pages/app/EventRegistration'
import ForgotPassword from '../pages/app/ForgotPassword'
import Register from '../pages/app/Register'
import ResetPassword from '../pages/app/ResetPassword'
import SignIn from '../pages/app/SignIn'
import Verify from '../pages/app/Verify'
import EnvironmentPage from '../pages/EnvironmentPage'
import Home from '../pages/Home'
import NotFound from '../pages/NotFound'
import RequireSession from '../session/RequireSession'

// The public site (SiteLayout) and the application host's pages (AppLayout,
// app.wolvstreet.com) are one build. Which host serves which paths is a
// hosting rule, not something the app detects.
//
// The Academy admin console (/admin/*) is its own chunk, loaded only when an
// /admin path is opened: the public site never downloads it.
const AdminRoutes = lazy(() => import('../pages/admin/AdminRoutes'))

function AdminPending() {
  return (
    <section className="ws-section ws-auth" aria-busy="true">
      <p className="ws-info">Loading.</p>
    </section>
  )
}

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route element={<AccessLayout />}>
          <Route path="/auth/sign-in" element={<SignIn />} />
          <Route path="/auth/register" element={<Register />} />
        </Route>
        <Route path="/auth/check-email" element={<CheckEmail />} />
        <Route path="/auth/verify" element={<Verify />} />
        <Route path="/auth/forgot" element={<ForgotPassword />} />
        <Route path="/auth/reset" element={<ResetPassword />} />
        <Route path="/account" element={<RequireSession><Account /></RequireSession>} />
        <Route path="/account/password" element={<RequireSession><ChangePassword /></RequireSession>} />
        <Route path="/my-academy/register/:slug" element={<EventRegistration />} />
        <Route path="/admin/*" element={<Suspense fallback={<AdminPending />}><AdminRoutes /></Suspense>} />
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
