import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { fetchCurrentUser, signOut as requestSignOut } from '../api/auth'
import { returnIntent } from '../intent/returnIntent'
import { SessionContext } from './useSession'
import { AMBIGUOUS, ANONYMOUS, initialSession, REFUSED, sessionFromError, sessionFromUser, shouldRevalidate, signOutOutcome, UNAVAILABLE } from './sessionModel'

// One session view for the application host, mounted by AppLayout only: the
// public site never reads authentication state (UX §16.4). Each /auth/me read
// is numbered and only the newest one is applied, so a slow earlier answer
// cannot overwrite a newer one (a sign-in, a sign-out).
export function SessionProvider({ children, intents = returnIntent }) {
  const [session, setSession] = useState(initialSession)
  const latest = useRef(0)
  const inFlight = useRef(null)
  const lastAt = useRef(null)
  const status = useRef(session.status)
  status.current = session.status

  const refresh = useCallback(async () => {
    const id = ++latest.current
    inFlight.current?.abort()
    const controller = new AbortController()
    inFlight.current = controller
    lastAt.current = Date.now()
    let next
    try {
      next = sessionFromUser(await fetchCurrentUser({ signal: controller.signal }))
    } catch (error) {
      if (error.name === 'AbortError') return null
      next = sessionFromError(error)
    } finally {
      if (inFlight.current === controller) inFlight.current = null
    }
    if (id !== latest.current) return null
    setSession(next)
    return next
  }, [])

  useEffect(() => {
    refresh()
    return () => inFlight.current?.abort()
  }, [refresh])

  useEffect(() => {
    const revalidate = () => {
      if (document.visibilityState === 'hidden') return
      if (shouldRevalidate({ status: status.current, inFlight: inFlight.current !== null, lastAt: lastAt.current, now: Date.now() })) refresh()
    }
    window.addEventListener('focus', revalidate)
    document.addEventListener('visibilitychange', revalidate)
    return () => {
      window.removeEventListener('focus', revalidate)
      document.removeEventListener('visibilitychange', revalidate)
    }
  }, [refresh])

  // Resolves to the outcome; the session view changes only on proof. A
  // refusal leaves it authenticated; an ambiguous failure shows unavailable
  // until /auth/me settles it either way. A proven sign-out marks the view
  // `signedOut` (in memory only) so sign-in can say so; the next /auth/me
  // read drops the mark. Only a proven sign-out clears the return intent
  // (D-18): a refusal never does, and an ambiguous failure only once /auth/me
  // has settled it as signed out.
  const signOut = useCallback(async () => {
    let failure = null
    try {
      await requestSignOut()
    } catch (error) {
      failure = error
    }
    const outcome = signOutOutcome(failure)
    if (outcome === REFUSED) return outcome
    latest.current += 1 // any read in flight predates this sign-out
    inFlight.current?.abort()
    if (outcome === AMBIGUOUS) {
      setSession({ status: UNAVAILABLE, user: null })
      refresh().then(next => {
        if (next?.status !== ANONYMOUS) return // still signed in, or unknown: the intent stays
        intents.clear()
        setSession(current => (current === next ? { ...next, signedOut: true } : current))
      })
      return outcome
    }
    intents.clear()
    setSession({ status: ANONYMOUS, user: null, signedOut: true })
    return outcome
  }, [refresh, intents])

  const value = useMemo(() => ({ ...session, refresh, signOut }), [session, refresh, signOut])
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>
}
