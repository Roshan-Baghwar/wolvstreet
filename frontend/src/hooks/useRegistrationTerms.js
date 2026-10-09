import { useCallback, useEffect, useState } from 'react'
import { fetchRegistrationTerms } from '../api/auth'

// The published consent versions (D-20), read from the backend every time the
// form is shown; never a built-in default. status: 'loading', 'ready'
// (`terms`), 'unavailable' (503 `registration_unavailable`: nothing is
// published, so no registration can succeed) or 'error' (retryable). Only
// 'ready' allows the form to be submitted: discovery fails closed.
export function useRegistrationTerms() {
  const [state, setState] = useState({ status: 'loading', terms: null })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    fetchRegistrationTerms({ signal: controller.signal })
      .then(terms => {
        const valid = typeof terms?.terms_of_service_version === 'string' && terms.terms_of_service_version !== ''
          && typeof terms?.privacy_policy_version === 'string' && terms.privacy_policy_version !== ''
        setState(valid
          ? { status: 'ready', terms: { termsOfService: terms.terms_of_service_version, privacyPolicy: terms.privacy_policy_version } }
          : { status: 'error', terms: null })
      })
      .catch(error => {
        if (error.name === 'AbortError') return
        setState({ status: error.status === 503 && error.code === 'registration_unavailable' ? 'unavailable' : 'error', terms: null })
      })
    return () => controller.abort()
  }, [attempt])

  const reload = useCallback(() => {
    setState({ status: 'loading', terms: null })
    setAttempt(value => value + 1)
  }, [])

  return { ...state, reload }
}
