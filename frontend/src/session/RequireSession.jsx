import { Navigate } from 'react-router-dom'
import { ANONYMOUS, AUTHENTICATED, UNAVAILABLE } from './sessionModel'
import { useSession } from './useSession'

// The protected-route boundary. Neutral until /auth/me answers; sign-in only
// for the expected 401, and only once (sign-in sends a visitor back here only
// when authenticated, so the two cannot loop); unreachable or failing is a
// retryable state, never a redirect. Rendering the page proves nothing: every
// API call it makes is authorized again by the server.
export default function RequireSession({ children }) {
  const { status, refresh } = useSession()
  if (status === AUTHENTICATED) return children
  if (status === ANONYMOUS) return <Navigate to="/auth/sign-in" replace />
  if (status === UNAVAILABLE) return <SessionUnavailable retry={refresh} />
  return <SessionPending />
}

export function SessionPending() {
  return (
    <section className="ws-section ws-auth" aria-busy="true" aria-live="polite">
      <p className="ws-info">Checking your session.</p>
    </section>
  )
}

export function SessionUnavailable({ retry }) {
  return (
    <section className="ws-section ws-auth" aria-labelledby="session-unavailable-title">
      <div className="ws-auth-head">
        <p className="ws-info">Application</p>
        <h1 id="session-unavailable-title">Not available</h1>
      </div>
      <p className="ws-auth-line">WOLVSTREET could not be reached, so your session could not be checked. Nothing has been changed.</p>
      <button type="button" className="ws-text-link" onClick={() => retry()}><span>Try again</span></button>
    </section>
  )
}
