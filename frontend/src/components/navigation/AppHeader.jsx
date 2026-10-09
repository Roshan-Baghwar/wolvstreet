import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { AMBIGUOUS, ANONYMOUS, AUTHENTICATED, REFUSED } from '../../session/sessionModel'
import { useSession } from '../../session/useSession'
import '../actions/actions.css'
import './SiteHeader.css'

const NOTICES = {
  [REFUSED]: 'Sign-out did not complete. You are still signed in.',
  [AMBIGUOUS]: 'Sign-out could not be confirmed. Checking your session.',
}

const SIGN_IN = '/auth/sign-in'

// The operational header: the mark, and once signed in the identity and Sign
// out. Sign-out is never claimed until the server has confirmed it: a 204,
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
