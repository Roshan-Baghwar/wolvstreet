import { useEffect, useId, useRef, useState } from 'react'
import { changePassword } from '../../api/auth'
import { TextLink } from '../../components/actions/Actions'
import { Field, FormMessage } from '../../components/forms/Form'
import { useCountdown } from '../../hooks/useCountdown'
import { useDocumentTitle } from '../../hooks/useDocumentTitle'
import { describePasswordChangeError } from '../../session/passwordChangeErrors'
import { useSession } from '../../session/useSession'
import './Auth.css'

// /account/password (Issue #134, G-1): the signed-in person changes their
// password through POST /auth/change-password (D-29). Shown only inside
// RequireSession. Success is claimed only on the 204: the server has then
// revoked every other session and set a new cookie for this browser, so the
// person stays signed in here and the page stays, with focus on its heading.
// A 401 asks the session again and lets the protected route respond; a lost
// answer is reported as unconfirmed, never as a failure or a success, and is
// never retried. Neither password is React state, logged, stored or put in
// the address; the current one is cleared when it is refused, and both go
// with the form on success. A forgotten password is reset from the sign-in
// page (/auth/forgot), not here: this page needs the current one.
export default function ChangePassword() {
  useDocumentTitle('Change password')
  const { refresh } = useSession()
  return <ChangePasswordForm refresh={refresh} />
}

export function ChangePasswordForm({ refresh, submit = changePassword }) {
  const id = useId()
  const current = useRef(null)
  const next = useRef(null)
  const message = useRef(null)
  const heading = useRef(null)
  const [pending, setPending] = useState(false)
  const [failure, setFailure] = useState(null)
  const [attempt, setAttempt] = useState(0)
  const [changed, setChanged] = useState(false)
  const wait = useCountdown(failure?.retryAfter ?? null, attempt)

  useEffect(() => { if (failure) message.current?.focus() }, [failure, attempt])
  useEffect(() => { if (changed) heading.current?.focus() }, [changed])

  const onSubmit = async event => {
    event.preventDefault()
    if (pending || wait > 0) return
    setPending(true)
    setFailure(null)
    try {
      await submit({ currentPassword: current.current.value, newPassword: next.current.value })
    } catch (error) {
      const described = describePasswordChangeError(error)
      if (described.clearCurrent && current.current) current.current.value = ''
      setFailure(described)
      setAttempt(value => value + 1)
      setPending(false)
      if (described.sessionEnded) refresh()
      return
    }
    setPending(false)
    setChanged(true)
  }

  if (changed) {
    return (
      <section className="ws-section ws-auth" aria-labelledby="page-title">
        <div className="ws-auth-head">
          <p className="ws-info">WOLVSTREET ID</p>
          <h1 id="page-title" ref={heading} tabIndex={-1}>Password changed</h1>
        </div>
        <p className="ws-auth-line" role="status">Your password has been changed. You are still signed in here. Every other browser and device where you were signed in has been signed out and will need your new password.</p>
        <TextLink to="/account">Back to Your WOLVSTREET</TextLink>
      </section>
    )
  }

  const fieldError = name => failure?.fields?.[name]

  return (
    <section className="ws-section ws-auth" aria-labelledby="page-title">
      <div className="ws-auth-head">
        <p className="ws-info">WOLVSTREET ID</p>
        <h1 id="page-title">Change password</h1>
      </div>
      <p className="ws-auth-line">Changing your password signs you out everywhere else. You stay signed in here.</p>
      <FormMessage failure={failure} wait={wait} messageRef={message} />
      <form className="ws-form" onSubmit={onSubmit} aria-busy={pending}>
        <Field id={`${id}-current`} label="Current password" name="current_password" type="password" autoComplete="current-password"
          required maxLength={1024} inputRef={current} error={fieldError('currentPassword')} />
        <Field id={`${id}-new`} label="New password" name="new_password" type="password" autoComplete="new-password"
          required maxLength={256} hint="12 to 128 characters." inputRef={next} error={fieldError('newPassword')} />
        <button type="submit" className="ws-button" disabled={pending || wait > 0}>{pending ? 'Changing password' : 'Change password'}</button>
      </form>
      <div className="ws-auth-aside">
        <TextLink to="/account">Back to Your WOLVSTREET</TextLink>
      </div>
    </section>
  )
}
