import { useCallback, useState } from 'react'
import { Navigate, NavLink, Outlet } from 'react-router-dom'
import AdminAccessDenied from '../pages/admin/AdminAccessDenied'
import { SessionPending, SessionUnavailable } from '../session/RequireSession'
import { isAdmin } from '../session/roles'
import { ANONYMOUS, AUTHENTICATED, UNAVAILABLE } from '../session/sessionModel'
import { useSession } from '../session/useSession'
import '../pages/admin/Admin.css'

// /admin/* (Milestone B-1, Issue #106; identities, G-3B Issue #142): the
// admin console, inside the application shell (AppLayout holds the session). The same four session
// states as RequireSession; signed in, only the exact `admin` role sees the
// console. Anyone else gets one neutral state that names no endpoint, and
// the console's pages, the only callers of the admin API, never render for
// them. An anonymous visitor signs in as usual and lands on /account (no
// return intent: the D-18 registry stays closed). The browser's view decides
// only what is shown: the server checks ADMIN on every call, and a refusal
// mid-session (403 forbidden, 401) is passed back here through onAccessLost.
export default function AdminLayout() {
  const { status, user, refresh } = useSession()
  const [denied, setDenied] = useState(false)
  const onAccessLost = useCallback(kind => {
    if (kind === 'forbidden') { setDenied(true); return true }
    if (kind === 'session-ended') { refresh(); return true }
    return false
  }, [refresh])

  if (status === ANONYMOUS) return <Navigate to="/auth/sign-in" replace />
  if (status === UNAVAILABLE) return <SessionUnavailable retry={refresh} />
  if (status !== AUTHENTICATED) return <SessionPending />
  if (denied || !isAdmin(user)) return <AdminAccessDenied />
  return (
    <>
      <nav className="ws-admin-nav" aria-label="Admin">
        <p className="ws-info">Academy admin</p>
        <NavLink to="/admin/academy/events">Events</NavLink>
        <NavLink to="/admin/identities">Identities</NavLink>
      </nav>
      <Outlet context={{ onAccessLost }} />
    </>
  )
}
