import { useCallback, useEffect, useState } from 'react'
import { listPublicEvents, upcomingEvents } from '../api/academy'

const TIMEOUT_MS = 8000

// Loads upcoming Academy events after first paint. The page never waits on
// it: status is 'loading', then 'ready' (possibly with no events) or 'error'.
export function useUpcomingEvents(limit = 3) {
  const [state, setState] = useState({ status: 'loading', events: [] })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    let timedOut = false
    const timer = setTimeout(() => { timedOut = true; controller.abort() }, TIMEOUT_MS)
    listPublicEvents({ signal: controller.signal })
      .then(events => setState({ status: 'ready', events: upcomingEvents(events, { limit }) }))
      .catch(error => {
        if (error.name !== 'AbortError' || timedOut) setState({ status: 'error', events: [] })
      })
      .finally(() => clearTimeout(timer))
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [attempt, limit])

  const retry = useCallback(() => {
    setState({ status: 'loading', events: [] })
    setAttempt(value => value + 1)
  }, [])

  return { ...state, retry }
}
