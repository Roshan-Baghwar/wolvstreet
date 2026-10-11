import { useCallback, useEffect, useState } from 'react'
import { listMyRegistrations } from '../api/academy.js'

// The caller's Academy registrations (GET /academy/me/registrations). status:
// 'loading', 'ready' (`registrations`), 'session-ended' (401) or 'error'
// (retryable with reload). Never retried by itself.
export function useMyRegistrations() {
  const [state, setState] = useState({ status: 'loading', registrations: null })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    listMyRegistrations({ signal: controller.signal })
      .then(registrations => setState({ status: 'ready', registrations }))
      .catch(error => {
        if (error.name === 'AbortError') return
        setState({ status: error.status === 401 ? 'session-ended' : 'error', registrations: null })
      })
    return () => controller.abort()
  }, [attempt])

  const reload = useCallback(() => {
    setState({ status: 'loading', registrations: null })
    setAttempt(value => value + 1)
  }, [])

  return { ...state, reload }
}
