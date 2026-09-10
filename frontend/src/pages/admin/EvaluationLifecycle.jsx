import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { getLegacyEvaluationCycles, getLegacyEvaluationPayments, getLegacyRewards } from '../../api/evaluations'
import { dateTime, label, money } from './evaluationFormat'
import './Finance.css'
import './Evaluations.css'

export default function EvaluationLifecycle() {
  const { enrollmentId } = useParams(), [archive, setArchive] = useState(null), [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController(), filter = { enrollment_id: enrollmentId, limit: 100 }
    Promise.all([getLegacyEvaluationCycles(filter, controller.signal), getLegacyEvaluationPayments(filter, controller.signal), getLegacyRewards(filter, controller.signal)])
      .then(([cycles, payments, rewards]) => setArchive({ cycles: cycles.items, payments: payments.items, rewards: rewards.items })).catch(e => { if (e.name !== 'AbortError') setError(e.message) })
    return () => controller.abort()
  }, [enrollmentId])
  return <div className="finance-page evaluation-page"><nav className="evaluation-breadcrumbs"><Link to="/admin/evaluations">Legacy Archive</Link></nav><header className="finance-page-header"><div><p className="evaluation-eyebrow">Read only</p><h1>Enrollment legacy history</h1><p>These retired records cannot be created, edited, paid manually, disbursed, or used to complete Academy enrollment.</p></div></header>
    {error ? <p role="alert">{error}</p> : !archive ? <p role="status">Loading historical records…</p> : <><section className="evaluation-panel"><h2>Evaluation cycles</h2>{archive.cycles.length ? archive.cycles.map(c => <article key={c.id}><h3>Cycle {c.cycle_number} · {label(c.historical_status)}</h3><p>Created {dateTime(c.created_at)}</p><ul>{c.attempts.map(a => <li key={a.id}>{label(a.phase)} — {label(a.status)}</li>)}</ul></article>) : <p>No historical cycles.</p>}</section><section className="evaluation-panel"><h2>Evaluation payment history</h2>{archive.payments.length ? archive.payments.map(p => <p key={p.id}>{money(p.amount, p.currency)} · {label(p.status)} · {dateTime(p.paid_at)}{p.reconciliation_code ? ' · Reconciliation required' : ''}</p>) : <p>No historical evaluation payments.</p>}</section><section className="evaluation-panel"><h2>Reward history</h2>{archive.rewards.length ? archive.rewards.map(r => <p key={r.id}>{money(r.amount_to_student)} · {label(r.historical_status)} · cycle {r.cycle_number}</p>) : <p>No historical rewards.</p>}</section></>}
  </div>
}
