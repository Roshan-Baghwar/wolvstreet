import { useEffect, useId, useRef, useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { getIdentity, lookupIdentity, restoreIdentity, suspendIdentity } from '../../api/identityAdmin'
import {
  ACTION_DONE, actionRefusal, CONFIRM, identityActions, identityFacts, identityFailure, identityStatusName, LOOKUP_MESSAGES,
} from '../../components/admin/adminIdentity'
import { Field, FormMessage } from '../../components/forms/Form'
import { Facts } from '../../components/page/PageIntro'
import { useDocumentTitle } from '../../hooks/useDocumentTitle'
import { useFocusReturn } from '../../hooks/useFocusReturn'
import { useSession } from '../../session/useSession'
import { AdminHead } from './AdminParts'

const OUTSIDE_CONSOLE = { onAccessLost: () => false }
const SEND = { suspend: suspendIdentity, restore: restoreIdentity }

// /admin/identities (G-3B, Issue #142): one identity found by its exact
// email address, its useful fields, and suspend or restore. No list, prefix
// or partial search; the address is sent in a POST body and never put in the
// URL. Only one request is in flight at a time, and none is ever repeated by
// itself: a 409 reads the identity again at once (its current state
// decides), and an unknown outcome offers no action until the identity is
// deliberately reloaded. A refusal of the session or the role goes to the
// layout (onAccessLost). The server decides every action; what is offered
// here is only an affordance.
export default function AdminIdentities() {
  useDocumentTitle('Identities')
  const { user } = useSession()
  const { onAccessLost } = useOutletContext() ?? OUTSIDE_CONSOLE
  const busy = useRef(false)
  const emailInput = useRef(null)
  const lookupMessage = useRef(null)
  const [email, setEmail] = useState('')
  const [lookupError, setLookupError] = useState(null) // a LOOKUP_MESSAGES key
  const [lookupAttempt, setLookupAttempt] = useState(0)
  const [pending, setPending] = useState(null) // 'lookup' | 'action' | 'reload'
  const [result, setResult] = useState(null) // { identity, notice, unknown, round }

  useEffect(() => { if (lookupError) lookupMessage.current?.focus() }, [lookupError, lookupAttempt])

  // One request at a time across the page: a second click while one is in
  // flight does nothing.
  const exclusive = async (kind, work) => {
    if (busy.current) return
    busy.current = true
    setPending(kind)
    try { await work() } finally { busy.current = false; setPending(null) }
  }

  const show = (identity, notice = null) => setResult(current => ({ identity, notice, unknown: false, round: (current?.round ?? 0) + 1 }))
  // The identity no longer exists: nothing of it, and no action, stays on
  // the page; the lookup form says so.
  const gone = () => {
    setResult(null)
    setLookupError('gone')
    setLookupAttempt(value => value + 1)
  }
  const uncertain = notice => setResult(current => ({ ...current, notice, unknown: true, round: current.round + 1 }))

  const onLookup = submitted => {
    submitted.preventDefault()
    const address = email.trim()
    if (!address) {
      setLookupError('empty')
      setLookupAttempt(value => value + 1)
      return
    }
    exclusive('lookup', async () => {
      setLookupError(null)
      setResult(null)
      try {
        show(await lookupIdentity(address))
      } catch (error) {
        const kind = identityFailure(error)
        if (onAccessLost(kind)) return
        setLookupError(LOOKUP_MESSAGES[kind] ? kind : 'failed')
        setLookupAttempt(value => value + 1)
      }
    })
  }

  // Reads the identity again; `message` is what led here, kept above the
  // fresh state. If the read itself fails the state is unknown.
  const reread = async (identityId, message = null) => {
    try {
      show(await getIdentity(identityId), message && { text: message, tone: 'error' })
    } catch (error) {
      const kind = identityFailure(error)
      if (onAccessLost(kind)) return
      if (kind === 'not-found') return gone()
      uncertain({ text: [message, 'The identity could not be reloaded, so its current state is unknown.'].filter(Boolean).join(' '), tone: 'error' })
    }
  }

  const onReload = () => exclusive('reload', () => reread(result.identity.id))

  // Sent once, never repeated by itself.
  const onAction = action => exclusive('action', async () => {
    const { id } = result.identity
    try {
      show(await SEND[action](id), { text: ACTION_DONE[action], tone: 'status' })
    } catch (error) {
      const kind = identityFailure(error)
      if (onAccessLost(kind)) return
      const refusal = actionRefusal(kind, action)
      if (refusal.gone) gone()
      else if (refusal.refresh) await reread(id, refusal.message)
      else if (refusal.unknown) uncertain({ text: refusal.message, tone: 'error' })
      else setResult(current => ({ ...current, notice: { text: refusal.message, tone: 'error' }, round: current.round + 1 }))
    }
  })

  return (
    <section className="ws-section ws-admin" aria-labelledby="page-title">
      <AdminHead label="Admin">Identities</AdminHead>
      <p className="ws-auth-line">Find one identity by its exact email address. There is no list and no partial search.</p>
      <form className="ws-form ws-admin-form" role="search" aria-label="Find an identity" onSubmit={onLookup} noValidate>
        <Field
          id="identity-email" name="email" type="email" label="Email address" value={email} maxLength={320} autoComplete="off" spellCheck={false}
          inputRef={emailInput} error={lookupError === 'empty' || lookupError === 'invalid' ? LOOKUP_MESSAGES[lookupError] : null}
          onChange={change => setEmail(change.target.value)}
        />
        <FormMessage failure={lookupError && { message: LOOKUP_MESSAGES[lookupError] }} messageRef={lookupMessage} />
        <div className="ws-admin-actions">
          <button type="submit" className="ws-button" disabled={pending === 'lookup'} aria-busy={pending === 'lookup'}>
            {pending === 'lookup' ? 'Finding' : 'Find identity'}
          </button>
        </div>
      </form>
      {result && <IdentityResult key={`${result.identity.id}:${result.round}`} result={result} me={user} pending={pending} onAction={onAction} onReload={onReload} />}
    </section>
  )
}

function IdentityResult({ result, me, pending, onAction, onReload }) {
  const { identity, notice, unknown } = result
  const heading = useRef(null)
  const message = useRef(null)
  const actionsTitle = useRef(null)
  const [confirming, setConfirming] = useState(null) // 'suspend' | 'restore'
  const { trigger, returnTo } = useFocusReturn(confirming !== null, actionsTitle)
  const offered = identityActions(identity, me)

  // Each new answer (a lookup, an action's outcome, a reload) mounts this
  // afresh, closing any confirmation: its notice, or else the identity's
  // heading, takes focus.
  useEffect(() => { (message.current ?? heading.current)?.focus() }, [])

  const dismiss = () => { returnTo(confirming); setConfirming(null) }

  return (
    <section className="ws-admin-identity" aria-labelledby="identity-title">
      <h2 id="identity-title" ref={heading} tabIndex={-1}>{identity.full_name}</h2>
      {notice?.tone === 'status' && <p className="ws-auth-status" role="status" ref={message} tabIndex={-1}>{notice.text}</p>}
      {notice?.tone === 'error' && <FormMessage failure={{ message: notice.text }} messageRef={message} />}
      <Facts items={identityFacts(identity)} />
      <section className="ws-admin-lifecycle" aria-labelledby="identity-actions-title">
        <h3 id="identity-actions-title" ref={actionsTitle} tabIndex={-1}>Status</h3>
        {unknown ? (
          <div>
            <p className="ws-auth-line">No action is offered until the identity is reloaded and its current state is known.</p>
            <ReloadButton pending={pending} onReload={onReload} />
          </div>
        ) : (
          <>
            {offered.kind === 'none' && <p className="ws-auth-line">{offered.note}</p>}
            {offered.kind !== 'none' && !confirming && (
              <div className="ws-admin-actions">
                <button type="button" ref={trigger(offered.kind)} className="ws-button ws-button-secondary" onClick={() => setConfirming(offered.kind)}>
                  {CONFIRM[offered.kind].button}
                </button>
              </div>
            )}
            {confirming && (
              <IdentityConfirm kind={confirming} identity={identity} pending={pending === 'action'} onConfirm={() => onAction(confirming)} onClose={dismiss} />
            )}
            {notice?.tone === 'error' && !confirming && <ReloadButton pending={pending} onReload={onReload} />}
          </>
        )}
      </section>
    </section>
  )
}

function ReloadButton({ pending, onReload }) {
  return (
    <button type="button" className="ws-text-link" onClick={onReload} disabled={pending !== null} aria-busy={pending === 'reload'}>
      <span>{pending === 'reload' ? 'Reloading' : 'Reload the identity'}</span>
    </button>
  )
}

function IdentityConfirm({ kind, identity, pending, onConfirm, onClose }) {
  const id = useId()
  const heading = useRef(null)
  const text = CONFIRM[kind]
  useEffect(() => { heading.current?.focus() }, [])
  const onSubmit = submitted => {
    submitted.preventDefault()
    if (!pending) onConfirm()
  }
  return (
    <form className="ws-form ws-admin-confirm" onSubmit={onSubmit} noValidate aria-labelledby={`${id}-title`}>
      <h4 id={`${id}-title`} ref={heading} tabIndex={-1}>{text.title}</h4>
      <p>{identity.full_name} · {identity.email} · {identityStatusName(identity.status)}</p>
      <ul className="ws-admin-consequences">{text.consequences.map(line => <li key={line}>{line}</li>)}</ul>
      <div className="ws-admin-actions">
        <button type="submit" className="ws-button" disabled={pending} aria-busy={pending}>{pending ? 'Sending' : text.button}</button>
        <button type="button" className="ws-text-link" onClick={onClose} disabled={pending}><span>Keep as it is</span></button>
      </div>
    </form>
  )
}
