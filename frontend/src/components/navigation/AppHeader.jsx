import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { isSiteCrossOrigin, siteUrl } from '../../app/appUrl'
import { isAccessPath, SIGN_IN_PATH } from '../../layouts/accessPaths'
import { AMBIGUOUS, ANONYMOUS, AUTHENTICATED, REFUSED } from '../../session/sessionModel'
import { useSession } from '../../session/useSession'
import '../actions/actions.css'
import './SiteHeader.css'

const NOTICES = {
  [REFUSED]: 'Sign-out did not complete. You are still signed in.',
  [AMBIGUOUS]: 'Sign-out could not be confirmed. Checking your session.',
}

const SIGN_IN = SIGN_IN_PATH

// The operational header: the mark; on the Access screen, the way back to the
// public site; elsewhere, signed out, a Sign in link (the Access screen is
// sign-in); once signed in, the identity and Sign out. Sign-out is never claimed until the server has confirmed it: a 204,
// or, after an ambiguous failure, a /auth/me 401.
export default function AppHeader() {
  const { status, user, signOut } = useSession()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const [pending, setPending] = useState(false)
  const [outcome, setOutcome] = useState(null)


  useEffect(() => { setOutcome(current => (current === AMBIGUOUS ? current : null)) }, [pathname])
  useEffect(() => {
    if (outcome !== AMBIGUOUS) return
    if (status === AUTHENTICATED) setOutcome(REFUSED)
    if (status === ANONYMOUS) { setOutcome(null); navigate(SIGN_IN, { replace: true }) }
  }, [outcome, status, navigate])

  const onSignOut = async () => {
    setPending(true)
    setOutcome(null)
    const result = await signOut()
    setPending(false)
    if (result === REFUSED || result === AMBIGUOUS) setOutcome(result)
    else navigate(SIGN_IN, { replace: true })
  }

  return (
    <>
      <header className="ws-app-header">
        <Link className="ws-mark" to="/">WOLVSTREET</Link>
        {isAccessPath(pathname) && <BackToSite />}
        {status === ANONYMOUS && !isAccessPath(pathname) && (
          <Link className="ws-text-link ws-app-signin" to={SIGN_IN}><span>Sign in</span></Link>
        )}
        {status === AUTHENTICATED && (
          <>
            <p className="ws-info ws-app-identity"><span className="ws-visually-hidden">Signed in as </span>{user.full_name}</p>
            <button type="button" className="ws-button ws-app-signout" onClick={onSignOut} disabled={pending} aria-busy={pending}>
              {pending ? 'Signing out' : 'Sign out'}
            </button>
          </>
        )}
      </header>
      {outcome && <p className="ws-app-notice" role="status">{NOTICES[outcome]}</p>}
    </>
  )
}

// Back to the public site (VITE_SITE_ORIGIN): a router link on one origin, a
// plain link when the public site is on its own host. A phone shows "Back ↗";
// the accessible name is "Back to WOLVSTREET" at every width.
function BackToSite() {
  const label = <span>Back<span className="ws-app-back-long"> to WOLVSTREET</span> <span aria-hidden="true">↗</span></span>
  return isSiteCrossOrigin()
    ? <a className="ws-text-link ws-app-back" href={siteUrl('/')}>{label}</a>
    : <Link className="ws-text-link ws-app-back" to="/">{label}</Link>
}
