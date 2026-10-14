import { useEffect, useId, useReducer, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { completePasswordReset } from '../../api/auth'
import { ButtonLink, TextLink } from '../../components/actions/Actions'
import { Field, FormMessage } from '../../components/forms/Form'
import { useCountdown } from '../../hooks/useCountdown'
import { useDocumentTitle } from '../../hooks/useDocumentTitle'
import { describeResetCompletionError, PASSWORD_RESET_COPY } from '../../session/passwordResetErrors'
import { initialReset, resetReducer } from '../../session/resetLink'
import { useSession } from '../../session/useSession'
import './Auth.css'

// /auth/reset#token=… (Issue #138, G-2B; D-10). The token is handled as the
// verification page handles its own (Verify.jsx): read once from the
// fragment, held in this route's memory and removed from the address bar at
// once, never stored, logged, rendered or sent anywhere but
// POST /auth/password-reset/complete. A link with no usable token is not
// sent at all, and shows the same answer as a link the server refuses.
// Success is claimed only on the 204: the server has then revoked every
// session and cleared this browser's cookie, and signed nobody in. The
// session view is read again once so a signed-in view here follows the
// cleared cookie; whatever that read answers, the reset stands, and the page
// neither signs in nor goes anywhere. The page is not gated by a session or
// an intent, and changes neither.
export default function ResetPassword() {
  useDocumentTitle('Choose a new password')
  const { refresh } = useSession()
  const location = useLocation()
  const { hash, pathname, search } = location
  const navigate = useNavigate()
  const [state, dispatch] = useReducer(resetReducer, hash, initialReset)
  const handled = useRef(location) // the location the state was last built from

  useEffect(() => {
    if (location !== handled.current) {
      handled.current = location
      if (hash) dispatch({ type: 'opened', hash })
    }
    if (hash) navigate({ pathname, search, hash: '' }, { replace: true })
  }, [location, hash, pathname, search, navigate])

  const onReset = () => {
    dispatch({ type: 'reset' })
    Promise.resolve().then(refresh).catch(() => {})
  }

  return <ResetPasswordForm key={state.link} token={state.token} reset={state.reset} refused={state.refused}
    onReset={onReset} onRefused={() => dispatch({ type: 'refused' })} />
}

// Holds no copy of the token: it uses the one it is given, and tells the
// owner of a reset or a refusal, which drops it. The new password is never
// React state, logged or stored, and goes with the form.
export function ResetPasswordForm({ token, reset = false, refused = false, onReset, onRefused, submit = completePasswordReset }) {
  const id = useId()
  const password = useRef(null)
  const message = useRef(null)
  const heading = useRef(null)
  const [pending, setPending] = useState(false)
  const [failure, setFailure] = useState(null)
  const [attempt, setAttempt] = useState(0)
  const wait = useCountdown(failure?.retryAfter ?? null, attempt)

  useEffect(() => { if (failure) message.current?.focus() }, [failure, attempt])
  useEffect(() => { if (reset || refused) heading.current?.focus() }, [reset, refused])

  const onSubmit = async event => {
    event.preventDefault()
    if (!token || pending || wait > 0) return
    setPending(true)
    setFailure(null)
    try {
      await submit({ token, newPassword: password.current.value })
    } catch (error) {
      const described = describeResetCompletionError(error)
      setPending(false)
      if (described.unusable) {
        onRefused()
        return
      }
      setFailure(described)
      setAttempt(value => value + 1)
      return
    }
    setPending(false)
    onReset()
  }

  if (reset) {
    return (
      <section className="ws-section ws-auth" aria-labelledby="page-title">
        <div className="ws-auth-head">
          <p className="ws-info">WOLVSTREET ID</p>
          <h1 id="page-title" ref={heading} tabIndex={-1}>Password reset</h1>
        </div>
        <p className="ws-auth-line" role="status">{PASSWORD_RESET_COPY.reset}</p>
        <ButtonLink to="/auth/sign-in">Sign in</ButtonLink>
      </section>
    )
  }

  if (!token) {
    return (
      <section className="ws-section ws-auth" aria-labelledby="page-title">
        <div className="ws-auth-head">
          <p className="ws-info">WOLVSTREET ID</p>
          <h1 id="page-title" ref={heading} tabIndex={-1}>Reset link not available</h1>
        </div>
        <p className="ws-auth-line">{PASSWORD_RESET_COPY.unusable}</p>
        <p className="ws-auth-line">{PASSWORD_RESET_COPY.reloaded}</p>
        <div className="ws-auth-aside">
          <TextLink to="/auth/forgot">Request a new reset link</TextLink>
          <TextLink to="/auth/sign-in">Sign in</TextLink>
        </div>
      </section>
    )
  }

  return (
    <section className="ws-section ws-auth" aria-labelledby="page-title">
      <div className="ws-auth-head">
        <p className="ws-info">WOLVSTREET ID</p>
        <h1 id="page-title">Choose a new password</h1>
      </div>
      <p className="ws-auth-line">{PASSWORD_RESET_COPY.resetLead}</p>
      <FormMessage failure={failure} wait={wait} messageRef={message} />
      <form className="ws-form" onSubmit={onSubmit} aria-busy={pending}>
        <Field id={`${id}-new`} label="New password" name="new_password" type="password" autoComplete="new-password"
          required maxLength={256} hint="12 to 128 characters." inputRef={password} error={failure?.fields?.newPassword} />
        <button type="submit" className="ws-button" disabled={pending || wait > 0}>{pending ? 'Setting new password' : 'Set new password'}</button>
      </form>
      <div className="ws-auth-aside">
        <p>Link expired or no longer working?</p>
        <TextLink to="/auth/forgot">Request a new reset link</TextLink>
      </div>
    </section>
  )
}
