import { useCallback, useEffect, useRef, useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { adminFailure } from '../components/admin/adminEvents.js'

// One admin API read for a console page (inside AdminLayout). status:
// 'loading', 'ready' (`data`), 'not-found' or 'error' (retryable with
// reload). A refusal of the session or the role goes to the layout, which
// replaces the page. Never retried by itself. The caller keys its component
// on what it reads, so a new subject starts from 'loading'.
const OUTSIDE_CONSOLE = { onAccessLost: () => false }

export function useAdminRead(read) {
  const { onAccessLost } = useOutletContext() ?? OUTSIDE_CONSOLE
  const reader = useRef(read)
  const [state, setState] = useState({ status: 'loading', data: null })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    reader.current(controller.signal)
      .then(data => setState({ status: 'ready', data }))
      .catch(error => {
        if (error.name === 'AbortError') return
        const kind = adminFailure(error)
        if (onAccessLost(kind)) return
        setState({ status: kind === 'not-found' ? 'not-found' : 'error', data: null })
      })
    return () => controller.abort()
  }, [attempt, onAccessLost])

  const reload = useCallback(() => {
    setState({ status: 'loading', data: null })
    setAttempt(value => value + 1)
  }, [])

  return { ...state, reload }
}
