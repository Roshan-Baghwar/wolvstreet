import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import * as api from '../../api/evaluations'
import { label, money, dateOnly, dateTime } from './evaluationFormat'
import './Finance.css'
import './Evaluations.css'

const PRE = 'wolvs_pre_evaluation', FINAL = 'wolvs_final_evaluation'
const accountFields = [{ name: 'account_provider', title: 'Account provider (optional)' }, { name: 'account_size', title: 'Account Size (optional)', type: 'number', min: '0', step: 'any' }]
const notesField = { name: 'notes', title: 'Notes (optional)', type: 'textarea' }

function ActionDialog({ action, busy, error, onSubmit, onClose }) {
  const ref = useRef(null)
  useEffect(() => {
    const node = ref.current
    const trigger = document.activeElement
    node.showModal()
    return () => { node.close(); if (trigger?.isConnected) trigger.focus() }
  }, [])
  return <dialog ref={ref} className="evaluation-dialog" aria-labelledby="evaluation-action-title" onCancel={event => { event.preventDefault(); if (!busy) onClose() }}>
    <form onSubmit={event => { event.preventDefault(); onSubmit(Object.fromEntries(new FormData(event.currentTarget))) }}>
      <h2 id="evaluation-action-title">{action.title}</h2>
      <p className="evaluation-dialog-context">{action.context}</p>
      <p className="evaluation-confirm-detail">{action.detail}</p>
      {(action.fields || []).map(field => <label key={field.name}>{field.title}{field.type === 'textarea' ? <textarea name={field.name} defaultValue={field.value || ''} rows="3" disabled={busy} /> : <input name={field.name} type={field.type || 'text'} defaultValue={field.value || ''} min={field.min} step={field.step} required={field.required} disabled={busy} />}</label>)}
      {error && <p className="evaluation-error" role="alert">{error}</p>}
      <div className="evaluation-actions"><button type="button" onClick={onClose} disabled={busy}>Cancel</button><button type="submit" className="primary" disabled={busy}>{busy ? 'Saving…' : action.submit || 'Confirm'}</button></div>
    </form>
  </dialog>
}

function Phase({ name, cycle, attempt, allowed, active, ask, mutate, busy }) {
  const phase = name === 'PRE' ? PRE : FINAL
  const create = () => ask({ title: `Create ${name} Evaluation`, detail: 'Account information is optional. Account Size has no assumed currency.', fields: accountFields, submit: `Create ${name}`, run: values => api.createEvaluationAttempt(cycle.id, { phase, account_provider: values.account_provider.trim() || null, account_size: values.account_size || null }), success: `${name} evaluation created` })
  const result = status => ask({ title: `${label(status)} ${name} Evaluation`, detail: `Phase: ${name}. Current status: ${label(attempt.status)}. Record the irreversible result: ${label(status)}. A failed phase closes this opportunity.`, fields: [{ ...notesField, value: attempt.notes }], submit: `Confirm ${name} ${label(status)}`, run: values => api.updateEvaluationAttempt(attempt.id, { status, notes: values.notes }), success: `${name} marked ${status}` })
  return <section className="evaluation-step"><h4>WOLVS {name} Evaluation</h4>
    <p><span className={`finance-status ${attempt?.status || ''}`}>{attempt ? label(attempt.status) : 'Not created'}</span></p>
    {attempt && <><p className="evaluation-meta">Provider: {attempt.account_provider || 'Not recorded'} · Account Size: {attempt.account_size ?? 'Not recorded'}</p>{attempt.started_at && <p className="evaluation-meta">Started {dateTime(attempt.started_at)}</p>}{attempt.ended_at && <p className="evaluation-meta">Result recorded {dateTime(attempt.ended_at)}</p>}{attempt.notes && <p className="evaluation-notes">{attempt.notes}</p>}</>}
    {active && allowed && !attempt && <button disabled={busy} onClick={create}>Create {name} Evaluation</button>}
    {active && cycle.result === 'in_progress' && attempt?.status === 'not_started' && <button disabled={busy} onClick={() => mutate(() => api.updateEvaluationAttempt(attempt.id, { status: 'in_progress' }), `${name} started`)}>Start {name}</button>}
    {active && cycle.result === 'in_progress' && attempt?.status === 'in_progress' && <div className="evaluation-actions"><button disabled={busy} onClick={() => result('passed')}>Pass {name}</button><button disabled={busy} onClick={() => result('failed')}>Fail {name}</button></div>}
    {!attempt && !allowed && <p className="evaluation-meta">{cycle.result === 'failed' ? 'This opportunity is closed.' : name === 'FINAL' ? 'Available after PRE passes.' : 'No new phase is available.'}</p>}
  </section>
}

function Cycle({ cycle, active, ask, mutate, busy }) {
  const pre = cycle.attempts.find(a => a.phase === PRE), final = cycle.attempts.find(a => a.phase === FINAL), reward = cycle.reward
  return <><p className="evaluation-meta">Cycle {cycle.cycle_number} · Created {dateTime(cycle.created_at)}</p>
    <div className="evaluation-phases"><Phase name="PRE" cycle={cycle} attempt={pre} allowed={cycle.result === 'in_progress'} {...{ active, ask, mutate, busy }} /><Phase name="FINAL" cycle={cycle} attempt={final} allowed={pre?.status === 'passed' && cycle.result === 'in_progress'} {...{ active, ask, mutate, busy }} /></div>
    <section className="evaluation-step"><h4>Result</h4><p><strong>{label(cycle.result)}</strong>{cycle.result === 'failed' && ' — This opportunity is closed. Later milestones remain independent.'}{cycle.result === 'passed' && ' — This cycle qualifies for its own Reward.'}</p></section>
    <section className="evaluation-step"><h4>Reward</h4>
      {reward ? <><p><span className={`finance-status ${cycle.reward_state}`}>{label(cycle.reward_state)}</span></p><dl className="evaluation-details"><div><dt>Amount to student</dt><dd>{money(reward.amount_to_student)}</dd></div><div><dt>Retained amount</dt><dd>{money(reward.amount_retained_by_wolvstreet)}</dd></div><div><dt>Received</dt><dd>{dateTime(reward.received_at)}</dd></div><div><dt>Disbursed</dt><dd>{dateTime(reward.paid_to_student_at)}</dd></div></dl>
        {active && !reward.paid_to_student_at && <button disabled={busy} onClick={() => ask({ title: 'Record Reward as Disbursed', detail: `Student amount: ${money(reward.amount_to_student)}. Retained: ${money(reward.amount_retained_by_wolvstreet)}. Receipt: ${reward.received_at ? dateTime(reward.received_at) + ' (preserved)' : 'Not recorded; receipt will be recorded at disbursement time'}. This records operational state only and does not transfer money electronically. This may make the enrollment eligible for early Academy completion. This action cannot be repeated.`, submit: 'Confirm disbursement recorded', run: () => api.disburseEvaluationReward(reward.id), success: 'Reward recorded as disbursed' })}>Record Reward as Disbursed</button>}
      </> : <><p>{cycle.result === 'passed' ? 'Reward record required.' : 'Requires PRE and FINAL passed in this cycle.'}</p>{active && cycle.result === 'passed' && <button disabled={busy} onClick={() => ask({ title: 'Create Reward Record', detail: 'Review both INR amounts before confirming. Creating a Reward record does not transfer money. One Reward belongs to this successful cycle.', fields: [{ name: 'amount_to_student', title: 'Amount to student (INR)', type: 'number', value: '50000', min: '0', step: '0.01', required: true }, { name: 'amount_retained_by_wolvstreet', title: 'Retained amount (INR)', type: 'number', min: '0', step: '0.01', required: true }], submit: 'Confirm Reward record', run: values => api.createEvaluationReward(cycle.id, values), success: 'Reward record created' })}>Create Reward Record</button>}</>}
      {reward && <p><Link to="/admin/rewards">View in Finance</Link></p>}
    </section>
  </>
}

export default function EvaluationLifecycle() {
  const { enrollmentId } = useParams()
  const [data, setData] = useState(null), [loading, setLoading] = useState(true), [loadError, setLoadError] = useState('')
  const [busy, setBusy] = useState(false), [action, setAction] = useState(null), [error, setError] = useState(''), [success, setSuccess] = useState(''), [retry, setRetry] = useState(0)
  const pending = useRef(false)
  const refresh = useCallback(async () => { const next = await api.getEvaluationLifecycle(enrollmentId); setData(next); return next }, [enrollmentId])
  useEffect(() => {
    const controller = new AbortController(); setLoading(true); setLoadError(''); setData(null); setAction(null); setError(''); setSuccess('')
    api.getEvaluationLifecycle(enrollmentId, controller.signal).then(setData).catch(e => { if (e.name !== 'AbortError') setLoadError(e.status === 404 ? 'Enrollment not found.' : e.message) }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [enrollmentId, retry])
  async function mutate(run, message, values) {
    if (pending.current) return
    pending.current = true; setBusy(true); setError(''); setSuccess('')
    try { await run(values); setAction(null); await refresh(); setSuccess(message) }
    catch (e) {
      setError(e.message || 'Unable to save the action.')
      // A conflict may mean another admin changed this workspace. Re-read and
      // remove the stale confirmation rather than treating it as a success.
      if (e.status === 409 || e.status === 402 || e.status === 400) { setAction(null); try { await refresh() } catch { setLoadError('Unable to refresh current state. Retry before making another change.') } }
      else { setAction(null); setLoadError('The action or refresh could not be confirmed. Reload current state before trying again.') }
    } finally { pending.current = false; setBusy(false) }
  }
  function ask(next, opportunity) { setError(''); setAction({ ...next, context: `${data.student.full_name} · ${data.student.email} · ${opportunity || data.product.name}` }) }
  const active = data?.status === 'active' && data?.product.type === 'academy' && !loadError
  return <div className="finance-page evaluation-page">
    <nav className="evaluation-breadcrumbs" aria-label="Lifecycle navigation"><Link to="/admin/evaluations">Evaluations</Link>{data && <Link to={`/admin/students/${data.student.id}`}>Student details & attendance</Link>}<Link to="/admin/rewards">Finance Rewards</Link></nav>
    {loading ? <p role="status">Loading evaluation lifecycle…</p> : loadError ? <section className="evaluation-panel" role="alert"><h1>Unable to load lifecycle</h1><p>{loadError}</p>{error && <p>{error}</p>}<button onClick={() => setRetry(n => n + 1)}>Try again</button></section> : data && data.product.type !== 'academy' ? <section className="evaluation-panel"><h1>Academy evaluations are not applicable</h1><p>This enrollment is for {data.product.name}. No Academy evaluation actions are available.</p></section> : data && <>
      <header className="evaluation-panel evaluation-header"><div><p className="evaluation-eyebrow">Academy / Evaluation & Completion</p><h1>{data.student.full_name}</h1><p>{data.product.name}</p><p className="evaluation-meta">{data.student.email} · {data.cohort?.name || 'No cohort assigned'}</p></div><span className={`finance-status ${data.status}`}>{label(data.status)}</span>
        <dl className="evaluation-details"><div><dt>Course start</dt><dd>{dateOnly(data.start_date)}</dd></div><div><dt>Course end</dt><dd>{dateOnly(data.end_date)}</dd></div><div><dt>Full Academy course fee</dt><dd>{money(data.fee_amount)}</dd></div><div><dt>Early completion</dt><dd>{data.early_completion_eligible ? 'Eligible' : 'Not yet eligible'}</dd></div><div><dt>Normal completion</dt><dd>{data.normal_completion_eligible === null ? 'Timing unknown' : data.normal_completion_eligible ? 'Eligible' : 'Not yet eligible'}</dd></div></dl>
        <p className="evaluation-fee-note">Evaluation fees are separate from the Academy course fee.</p>
      </header>
      <div aria-live="polite" role="status">{success && <p className="evaluation-success">{success}</p>}</div>
      {error && <p className="evaluation-error" role="alert">{error}</p>}
      {data.completed ? <section className="evaluation-panel"><h2>Academy Completed</h2><p>This workspace is historical. Evaluation, Reward and attendance history remain available. No new lifecycle actions are offered.</p></section> : data.early_completion_eligible || data.normal_completion_eligible ? <section className="evaluation-panel evaluation-completion"><h2>{data.normal_completion_eligible ? 'Academy Completion Available' : 'Early Completion Available'}</h2><p>{data.early_completion_eligible ? 'The student has qualified for early Academy completion and may still attend the full course and use later paid evaluation opportunities.' : 'The scheduled course has ended. Evaluation success is not required for normal completion.'}</p><p>The full Academy course price is unchanged, whether already paid or still owed. Early exit is optional and creates no refund, proration or credit. No action is required to continue the course while Active.</p>
        {active && <button className="primary" disabled={busy} onClick={() => ask({ title: data.normal_completion_eligible ? 'Complete Academy' : 'Complete Academy Early', detail: 'The student will no longer have an Active Academy enrollment and will leave the active attendance roster. Remaining attendance is no longer expected. No Academy fee refund or proration occurs. Historical evaluations and Rewards remain preserved. No WOLVS Floor enrollment is created automatically.', submit: 'Confirm Academy completion', run: () => api.completeAcademy(enrollmentId), success: 'Academy enrollment completed' })}>{data.normal_completion_eligible ? 'Complete Academy' : 'Complete Academy Early'}</button>}
      </section> : null}
      {!active && !data.completed && <p className="evaluation-panel">Enrollment is {label(data.status)}. Lifecycle actions require an Active Academy enrollment.</p>}
      <h2 className="evaluation-section-title">Evaluation Opportunities</h2>
      {!data.opportunities.length && <section className="evaluation-panel"><p>No milestone schedule is available: {label(data.timing_unknown_reason)}. Confirm the cohort and course duration.</p></section>}
      {data.opportunities.map(o => <article key={o.opportunity_number} className="evaluation-panel evaluation-opportunity" aria-labelledby={`opportunity-${o.opportunity_number}`}>
        <header><div><p className="evaluation-eyebrow">Course milestone {o.opportunity_number}</p><h3 id={`opportunity-${o.opportunity_number}`}>Evaluation Opportunity {o.opportunity_number}</h3><p className="evaluation-meta">{o.state === 'historical' ? 'Historical milestone · outside the current schedule · read-only' : `Available from ${dateOnly(o.available_from)}`}</p></div><span className={`finance-status ${o.state}`}>{o.state === 'not_yet_available' ? `Opens ${dateOnly(o.available_from)}` : label(o.state)}</span></header>
        {!o.is_used && o.state !== 'historical' && <p>{o.is_available ? 'Optional participation. Earlier unused opportunities do not need to be taken first.' : o.state === 'cycle_in_progress' ? 'Finish the current evaluation before starting another opportunity.' : o.state === 'earlier_milestone' ? 'Not used. Participation has already moved to a later milestone.' : o.state === 'inactive' ? 'Unavailable because the enrollment is no longer Active.' : 'Not used. Participation opens on the date above.'}</p>}
        <section className="evaluation-step"><h4>Evaluation Fee</h4>{o.payment ? <><p><strong>{money(o.payment.amount, o.payment.currency)}</strong> · <span className={`finance-status ${o.payment.status}`}>{label(o.payment.status)}</span></p><p className="evaluation-meta">Paid: {dateTime(o.payment.paid_at)} · Reference: {o.payment.gateway_ref || 'Not recorded'}</p>
          {active && o.is_available && ['pending', 'failed'].includes(o.payment.status) && <button disabled={busy} onClick={() => ask({ title: 'Mark Evaluation Fee Paid', detail: `Record ${money(o.payment.amount, o.payment.currency)} (${o.payment.currency}) as paid for Opportunity ${o.opportunity_number}. Confirm receipt first. Paid cannot be reversed. This does not change the Academy course payment.`, fields: [{ name: 'gateway_ref', title: 'Payment reference (optional)' }], submit: 'Confirm fee Paid', run: values => api.recordEvaluationPayment(o.payment.id, { status: 'paid', gateway_ref: values.gateway_ref.trim() || null }), success: 'Evaluation fee recorded as paid' }, `Opportunity ${o.opportunity_number}`)}>Mark Evaluation Fee Paid</button>}
        </> : <><p>{money(data.evaluation_fee_amount)} · No evaluation fee recorded</p>{active && o.is_available && <button disabled={busy} onClick={() => mutate(() => api.createEvaluationPayment(enrollmentId, o.opportunity_number), 'Evaluation fee created')}>Create Evaluation Fee</button>}</>}
          {active && o.is_available && !o.cycle && o.payment?.status === 'paid' && <button className="primary" disabled={busy} onClick={() => mutate(() => api.createEvaluationCycle(enrollmentId, o.opportunity_number), 'Evaluation started; PRE required')}>Start Evaluation</button>}
        </section>
        {o.cycle && <Cycle cycle={o.cycle} active={active && o.state !== 'historical'} ask={next => ask(next, `Opportunity ${o.opportunity_number}`)} {...{ mutate, busy }} />}
      </article>)}
      {data.cycles.some(c => c.is_legacy) && <section><h2>Legacy Evaluation History</h2><p>These records have no confirmed course milestone.</p>{data.cycles.filter(c => c.is_legacy).map(c => <article className="evaluation-panel" key={c.id}><h3>Legacy cycle {c.cycle_number}</h3><Cycle cycle={c} active={active} ask={next => ask(next, `Legacy cycle ${c.cycle_number}`)} {...{ mutate, busy }} /></article>)}</section>}
      {data.legacy_payments.length > 0 && <section className="evaluation-panel"><h2>Legacy Evaluation Payments</h2>{data.legacy_payments.map(p => <p key={p.id}>{money(p.amount, p.currency)} · {label(p.status)} · Paid {dateTime(p.paid_at)} · {p.gateway_ref || 'No reference'}</p>)}</section>}
    </>}
    {action && <ActionDialog action={action} busy={busy} error={error} onClose={() => setAction(null)} onSubmit={values => mutate(action.run, action.success, values)} />}
  </div>
}
