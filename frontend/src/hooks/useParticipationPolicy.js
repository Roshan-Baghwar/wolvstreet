import { useCallback, useEffect, useState } from 'react'
import { getParticipationPolicy } from '../api/academy.js'
import { POLICY_PUBLISHED, POLICY_UNKNOWN, POLICY_UNPUBLISHED } from '../components/home/eventFormat.js'

const POLICY_KEY = 'academy_participation'

// The published Academy participation-policy version (OQ-4, Academy spec
// §9.9.4), read from the backend each time; never a built-in default and
// never retried automatically. status: 'idle' (not enabled), 'loading',
// 'ready' ({policy, version}), 'unavailable' (503
// academy_registration_unavailable: nothing is published) or 'error'
// (retryable with reload). A response that is not exactly the one policy key
// with a non-blank version of at most 64 characters, without surrounding
// whitespace, is an error: the version is an exact opaque identifier (§9.9.3),
// never trimmed into a valid one. Discovery fails closed.
export function useParticipationPolicy({ enabled = true } = {}) {
  const [state, setState] = useState({ status: enabled ? 'loading' : 'idle', policy: null })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (!enabled) return undefined
    const controller = new AbortController()
    setState(value => (value.status === 'loading' ? value : { status: 'loading', policy: null }))
    getParticipationPolicy({ signal: controller.signal })
      .then(body => setState(validPolicy(body) ? { status: 'ready', policy: { policy: body.policy, version: body.version } } : { status: 'error', policy: null }))
      .catch(error => {
        if (error.name === 'AbortError') return
        setState({ status: error.status === 503 && error.code === 'academy_registration_unavailable' ? 'unavailable' : 'error', policy: null })
      })
    return () => controller.abort()
  }, [enabled, attempt])

  const reload = useCallback(() => {
    setState({ status: 'loading', policy: null })
    setAttempt(value => value + 1)
  }, [])

  return { ...state, reload }
}

export function validPolicy(body) {
  const version = body?.version
  return body?.policy === POLICY_KEY && typeof version === 'string' && version !== '' && version === version.trim() && version.length <= 64
}

// What availability needs from the hook's state (eventFormat.js).
export function policyAvailability(status) {
  if (status === 'ready') return POLICY_PUBLISHED
  if (status === 'unavailable') return POLICY_UNPUBLISHED
  return POLICY_UNKNOWN
}
