import { useEffect, useId, useRef, useState } from 'react'
import { requestPasswordReset } from '../../api/auth'
import { TextLink } from '../../components/actions/Actions'
import { Field, FormMessage } from '../../components/forms/Form'
import { useCountdown } from '../../hooks/useCountdown'
import { useDocumentTitle } from '../../hooks/useDocumentTitle'
import { describeResetRequestError, PASSWORD_RESET_COPY } from '../../session/passwordResetErrors'
import './Auth.css'

// /auth/forgot (Issue #138, G-2B; D-10): ask for a password-reset link
// through POST /auth/password-reset/request. Reachable with or without a
// session or an intent, and changes neither. The backend answers every
// address the same way, so this page does too: it never says whether the
// address has an identity, whether a link was issued, or that an email was
// sent (there is no production email delivery yet). The address is not
// stored or carried to another page; a request is made only when the
// person asks, and a wait the server sets is shown, never retried.
export default function ForgotPassword() {
  useDocumentTitle('Reset your password')
  return <ForgotPasswordForm />
}

export function ForgotPasswordForm({ submit = requestPasswordReset }) {
  const id = useId()
  const [email, setEmail] = useState('')
  const message = useRef(null)
  const [pending, setPending] = useState(false)
  const [failure, setFailure] = useState(null)
  const [accepted, setAccepted] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const wait = useCountdown(failure?.retryAfter ?? null, attempt)

  useEffect(() => { if (failure) message.current?.focus() }, [failure, attempt])

  const onSubmit = async event => {
    event.preventDefault()
    if (pending || wait > 0) return
    setPending(true)
    setFailure(null)
    setAccepted(false)
    try {
      await submit({ email: email.trim() })
      setAccepted(true)
    } catch (error) {
      setFailure(describeResetRequestError(error))
      setAttempt(value => value + 1)
    }
    setPending(false)
  }

  return (
    <section className="ws-section ws-auth" aria-labelledby="page-title">
      <div className="ws-auth-head">
        <p className="ws-info">WOLVSTREET ID</p>
        <h1 id="page-title">Reset your password</h1>
      </div>
      <p className="ws-auth-line">{PASSWORD_RESET_COPY.requestLead}</p>
      <FormMessage failure={failure} wait={wait} messageRef={message} />
      <p className="ws-auth-status" role="status" hidden={!accepted}>{accepted ? PASSWORD_RESET_COPY.accepted : ''}</p>
      <form className="ws-form" onSubmit={onSubmit} aria-busy={pending}>
        <Field id={`${id}-email`} label="Email" name="email" type="email" autoComplete="email" required spellCheck={false}
          value={email} onChange={event => setEmail(event.target.value)} error={failure?.fields?.email} />
        <button type="submit" className="ws-button" disabled={pending || wait > 0}>{pending ? 'Requesting' : 'Request reset link'}</button>
      </form>
      <div className="ws-auth-aside">
        <p>Remembered it?</p>
        <TextLink to="/auth/sign-in">Sign in</TextLink>
      </div>
    </section>
  )
}
