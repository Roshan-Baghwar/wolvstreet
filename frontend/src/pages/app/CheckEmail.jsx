import { useEffect, useId, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { resendVerification } from '../../api/auth'
import { TextLink } from '../../components/actions/Actions'
import { EventContextBySlug } from '../../components/academy/EventContext'
import { Field, FormMessage } from '../../components/forms/Form'
import { useCountdown } from '../../hooks/useCountdown'
import { useDocumentTitle } from '../../hooks/useDocumentTitle'
import { returnIntent } from '../../intent/returnIntent'
import { describeResendError } from '../../session/lifecycleErrors'
import { pendingRegistrationEmail } from '../../session/pendingRegistration'
import './Auth.css'

const CHECK_EMAIL_COPY = Object.freeze({
  received: 'Registration received. Before you can sign in, your email address must be verified: open the verification link for it and enter the password you chose.',
  lead: 'Before you can sign in, your email address must be verified: open the verification link for it and enter the password you chose when you registered.',
  resend: 'Request a new verification link for your address. The answer is the same for every address.',
  accepted: 'Request received. The answer is the same for every address, so this page cannot confirm whether a verification link was issued or delivered. If you have a working link, use the most recent one.',
  // X-1, X-6 (Issue #106 Slice D-b): only while this browser holds an event-registration intent.
  intent: 'After verifying, sign in in this browser and you will be brought back to this event to confirm your registration. If you verify on another device, sign in there and open the event again. Verifying alone does not sign you in or register you.',
})

// /auth/check-email (Issue #98 slice B). Reachable directly, with or without
// a session or an intent, so a pending person can always come back to it.
// Nothing here says an email was sent or delivered: there is no production
// email delivery yet, and the backend answers every request the same way so
// that it reveals nothing about any address. Resending happens only when the
// person asks; a wait the server sets is shown, never retried.
export default function CheckEmail() {
  useDocumentTitle('Verify your email address')
  const { state } = useLocation()
  const [intent, setIntent] = useState(null)
  useEffect(() => { setIntent(returnIntent.read()) }, [])
  const eventSlug = intent?.kind === 'academy.event.register' ? intent.params.slug : null
  return <CheckEmailForm registered={state?.registered === true} initialEmail={pendingRegistrationEmail()} eventSlug={eventSlug} />
}

export function CheckEmailForm({ registered = false, initialEmail = '', eventSlug = null, submit = resendVerification }) {
  const id = useId()
  const [email, setEmail] = useState(initialEmail)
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
      setFailure(describeResendError(error))
      setAttempt(value => value + 1)
    }
    setPending(false)
  }

  return (
    <section className="ws-section ws-auth" aria-labelledby="page-title">
      <div className="ws-auth-head">
        <p className="ws-info">WOLVSTREET identity</p>
        <h1 id="page-title">Verify your email address</h1>
      </div>
      {eventSlug && <EventContextBySlug slug={eventSlug} />}
      <p className="ws-auth-line">{registered ? CHECK_EMAIL_COPY.received : CHECK_EMAIL_COPY.lead}</p>
      {eventSlug && <p className="ws-auth-line">{CHECK_EMAIL_COPY.intent}</p>}
      <div className="ws-auth-part">
        <h2 id="resend-title">No link, or it no longer works?</h2>
        <p className="ws-auth-line">{CHECK_EMAIL_COPY.resend}</p>
      </div>
      <FormMessage failure={failure} wait={wait} messageRef={message} />
      <p className="ws-auth-status" role="status" hidden={!accepted}>{accepted ? CHECK_EMAIL_COPY.accepted : ''}</p>
      <form className="ws-form" onSubmit={onSubmit} aria-busy={pending} aria-labelledby="resend-title">
        <Field id={`${id}-email`} label="Email" name="email" type="email" autoComplete="email" required spellCheck={false}
          value={email} onChange={event => setEmail(event.target.value)} error={failure?.fields?.email} />
        <button type="submit" className="ws-button" disabled={pending || wait > 0}>{pending ? 'Requesting' : 'Request a new link'}</button>
      </form>
      <div className="ws-auth-aside">
        <p>Already verified?</p>
        <TextLink to="/auth/sign-in">Sign in</TextLink>
      </div>
    </section>
  )
}
