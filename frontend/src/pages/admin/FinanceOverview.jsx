import { useEffect, useState } from 'react'
import FinanceNav from '../../components/Finance/FinanceNav'
import { getFinanceSummary } from '../../api/finance'
import './Finance.css'

const metricGroups = [
  { key: 'current', label: 'Current gross collections', description: 'Authoritative settled totals for active Academy and Lab products.', metrics: [
    ['gross_collections_this_month', 'Gross collections', 'Settled this UTC month · not recognized revenue', true, 'headline'],
    ['academy_gross_collections_this_month', 'Academy gross collections', 'Classified course-fee payments', true],
    ['lab_initial_gross_collections_this_month', 'Lab initial collections', 'Classified initial memberships', true],
    ['lab_renewal_gross_collections_this_month', 'Lab renewal collections', 'Classified renewals', true],
  ] },
  { key: 'pipeline', label: 'Billing pipeline', description: 'Current payment and subscription state; pending orders are not collections.', metrics: [
    ['pending_billing_orders', 'Pending billing orders', 'Not included in collections'],
    ['paid_enrollment_payments_this_month', 'Paid enrollment payments', 'Current UTC month'],
    ['pending_payment_attempts', 'Pending payment attempts', 'Current state · all time'],
    ['active_subscriptions', 'Active subscriptions', 'Current state'],
    ['active_renewals_due_within_30_days', 'Renewals due', 'Next 30 India-local days'],
  ] },
  { key: 'attention', label: 'Operational attention', description: 'Records that may need review or explicit follow-up.', metrics: [
    ['unclassified_payment_records', 'Unclassified records', 'Operational review required'],
    ['failed_payment_attempts', 'Failed payment attempts', 'Current state · all time'],
    ['refunded_payment_records', 'Refunded payment records', 'Current state · all time'],
    ['past_due_subscriptions', 'Past-due subscriptions', 'Explicit status'],
  ] },
  { key: 'historical', label: 'Historical and legacy context', description: 'Retired financial history kept for reconciliation and audit context.', metrics: [
    ['legacy_evaluation_gross_collections_this_month', 'Legacy evaluation collections', 'Historical category only', true],
  ] },
]

const money = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 })

export default function FinanceOverview() {
  const [summary, setSummary] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  async function load() { setLoading(true); setError(''); try { setSummary(await getFinanceSummary()) } catch (requestError) { setError(requestError.message || 'Unable to load Finance overview.') } finally { setLoading(false) } }
  useEffect(() => { load() }, [])
  return <div className="finance-page">
    <header className="finance-page-header"><div><span className="page-kicker">FINANCE</span><h2>Finance</h2><p>Operational gross collections and billing state. These figures are not recognized revenue, profit, taxable income, or cash-in-bank.</p></div></header>
    <FinanceNav />
    {error && <div className="finance-alert" role="alert">{error} <button className="finance-retry" type="button" onClick={load}>Retry</button></div>}
    {loading ? <div className="finance-state" role="status">Loading Finance overview...</div> : !error && summary && <div className="finance-metric-groups" aria-label="Finance summary">
      {metricGroups.map((group) => <section className={`finance-metric-group finance-metric-group--${group.key}`} aria-labelledby={`finance-group-${group.key}`} key={group.key}><header><div><span className="finance-group-kicker">{group.key === 'historical' ? 'RETIRED CONTEXT' : group.key === 'attention' ? 'REVIEW' : 'FINANCE'}</span><h3 id={`finance-group-${group.key}`}>{group.label}</h3><p>{group.description}</p></div></header><div className="finance-metric-grid">{group.metrics.map(([key, label, context, currency, tone]) => <article className={`finance-metric ${tone ? `finance-metric--${tone}` : ''}`} key={key}><span>{label}</span><strong>{currency ? money.format(Number(summary[key])) : Number(summary[key]).toLocaleString('en-IN')}</strong><small>{context}</small></article>)}</div></section>)}
    </div>}
  </div>
}
