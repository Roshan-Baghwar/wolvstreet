import { useCallback, useEffect, useState } from 'react'
import { getPublicEvent } from '../api/academy'

const TIMEOUT_MS = 8000

// Loads one public Academy event by slug. status is 'loading', then 'ready',
// 'not-found' (the backend's 404: unknown or not public) or 'error'. The
// caller keys its component on the slug, so a new slug starts from 'loading'.
export function usePublicEvent(slug) {
  const [state, setState] = useState({ status: 'loading', event: null })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    let timedOut = false
    const timer = setTimeout(() => { timedOut = true; controller.abort() }, TIMEOUT_MS)
    getPublicEvent(slug, { signal: controller.signal })
      .then(event => setState({ status: 'ready', event }))
      .catch(error => {
        if (error.name === 'AbortError' && !timedOut) return
        setState({ status: error.status === 404 ? 'not-found' : 'error', event: null })
      })
      .finally(() => clearTimeout(timer))
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [slug, attempt])

  const retry = useCallback(() => {
    setState({ status: 'loading', event: null })
    setAttempt(value => value + 1)
  }, [])

  return { ...state, retry }
}
